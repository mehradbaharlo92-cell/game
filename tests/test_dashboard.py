import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

from framesense.main import MainWindow


def test_dashboard_pages_navigate_and_refresh(monkeypatch):
    monkeypatch.setattr(
        "framesense.main.collect_graphics_adapters",
        lambda: [SimpleNamespace(vendor="AMD", name="Test Radeon Adapter")],
    )
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert window.pages.count() == 5
    assert "Test Radeon Adapter" in window.hardware_inventory.text()
    assert window.gpu_card.value.text() == "DETECTED"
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
    assert "Test Radeon Adapter" in window.hardware_details.text()
    assert "GPU: unavailable" in window.performance_summary.text()
    assert window.scan_games_button.isEnabled()
    assert window.games_list.count() >= 1
    if window.games_list.item(0).data(256):
        assert window.games_list.item(0).toolTip().startswith("Install location")
    assert "LAST UPDATE" in window.statusBar().currentMessage()

    window.close()
    app.processEvents()


def test_history_chart_accepts_optional_gpu_samples():
    from framesense.main import HistoryChart

    chart = HistoryChart()
    chart.add_sample(20.0, 40.0)
    chart.add_sample(25.0, 45.0, 70.0)

    assert list(chart.cpu) == [20.0, 25.0]
    assert list(chart.memory) == [40.0, 45.0]
    assert list(chart.gpu) == [None, 70.0]


def test_gpu_chart_legend_tracks_available_history():
    from framesense.main import HistoryChart, MainWindow

    chart = HistoryChart()
    panel = MainWindow._chart_panel(chart, "Test chart")
    assert panel is not None
    assert chart.gpu_legend.isHidden()

    chart.add_sample(20.0, 30.0)
    assert chart.gpu_legend.isHidden()

    chart.add_sample(25.0, 35.0, 68.0)
    assert not chart.gpu_legend.isHidden()

    # A missing latest reading must not erase the previously collected GPU history.
    chart.add_sample(30.0, 40.0)
    assert not chart.gpu_legend.isHidden()
    assert list(chart.gpu) == [None, 68.0, None]
