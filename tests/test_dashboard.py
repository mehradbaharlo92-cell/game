import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

from framesense.main import MainWindow


def wait_for_game_scan(window, app):
    """Process Qt events until the initial asynchronous library scan completes."""
    from PySide6.QtCore import QEventLoop, QTimer

    if window.scan_games_button.isEnabled():
        return
    loop = QEventLoop()
    poll = QTimer()
    poll.setInterval(10)
    poll.timeout.connect(
        lambda: loop.quit() if window.scan_games_button.isEnabled() else None
    )
    timeout = QTimer()
    timeout.setSingleShot(True)
    timeout.timeout.connect(loop.quit)
    poll.start()
    timeout.start(5000)
    loop.exec()
    poll.stop()
    timeout.stop()
    app.processEvents()
    assert window.scan_games_button.isEnabled(), "Game library scan did not finish"


def test_dashboard_pages_navigate_and_refresh(monkeypatch):
    monkeypatch.setattr(
        "framesense.main.collect_graphics_adapters",
        lambda: [SimpleNamespace(vendor="AMD", name="Test Radeon Adapter")],
    )
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_game_scan(window, app)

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


def test_game_library_search_filters_title_launcher_and_path(monkeypatch, tmp_path):
    from framesense.games import GameEntry

    install_a = tmp_path / "AlphaGame"
    install_b = tmp_path / "BetaGame"
    install_a.mkdir()
    install_b.mkdir()
    games = [
        GameEntry("Alpha Quest", str(install_a), "Steam"),
        GameEntry("Beta Arena", str(install_b), "Epic Games"),
    ]
    monkeypatch.setattr("framesense.main.discover_installed_games", lambda: games)
    monkeypatch.setattr("framesense.main.detect_running_games", lambda entries: {
        str(install_a.resolve()).casefold()
    })
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_game_scan(window, app)

    assert window.games_list.count() == 2
    assert "2 installed" in window.games_count.text()
    assert "1 running" in window.games_count.text()

    window.games_search.setText("beta")
    assert window.games_list.count() == 1
    assert "Beta Arena" in window.games_list.item(0).text()
    assert "showing 1" in window.games_count.text()

    window.games_search.setText("epic")
    assert window.games_list.count() == 1
    assert "Beta Arena" in window.games_list.item(0).text()

    window.games_search.setText(str(install_a))
    assert window.games_list.count() == 1
    assert "Alpha Quest" in window.games_list.item(0).text()

    window.games_search.setText("not found")
    assert window.games_list.count() == 1
    assert "No games match your search" in window.games_list.item(0).text()

    window.close()
    app.processEvents()


def test_game_library_search_survives_rescan(monkeypatch, tmp_path):
    from framesense.games import GameEntry

    install = tmp_path / "SearchableGame"
    install.mkdir()
    game = GameEntry("Searchable Game", str(install), "Steam")
    monkeypatch.setattr("framesense.main.discover_installed_games", lambda: [game])
    monkeypatch.setattr("framesense.main.detect_running_games", lambda entries: set())
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.games_search.setText("searchable")
    window.refresh_games()
    wait_for_game_scan(window, app)

    assert window.games_search.text() == "searchable"
    assert window.games_list.count() == 1
    assert "Searchable Game" in window.games_list.item(0).text()

    window.close()
    app.processEvents()


def test_game_selection_populates_details_and_copy_action(monkeypatch, tmp_path):
    from framesense.games import GameEntry
    install = tmp_path / "SelectedGame"
    install.mkdir()
    game = GameEntry("Selected Adventure", str(install), "Steam")
    monkeypatch.setattr("framesense.main.discover_installed_games", lambda: [game])
    monkeypatch.setattr("framesense.main.detect_running_games", lambda entries: {str(install.resolve()).casefold()})
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_game_scan(window, app)
    assert window.game_detail_name.text() == "Selected Adventure"
    assert "RUNNING NOW" in window.game_detail_status.text()
    assert "Steam" in window.game_detail_source.text()
    assert str(install.resolve()) in window.game_detail_path.text()
    assert window.copy_game_path_button.isEnabled()
    window._copy_selected_game_path()
    assert app.clipboard().text() == str(install.resolve())
    window.close()
    app.processEvents()


def test_game_details_reset_when_search_has_no_results(monkeypatch, tmp_path):
    from framesense.games import GameEntry
    install = tmp_path / "AvailableGame"
    install.mkdir()
    game = GameEntry("Available Game", str(install), "Epic Games")
    monkeypatch.setattr("framesense.main.discover_installed_games", lambda: [game])
    monkeypatch.setattr("framesense.main.detect_running_games", lambda entries: set())
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_game_scan(window, app)
    window.games_search.setText("missing")
    assert window.game_detail_name.text() == "Select a game"
    assert not window.copy_game_path_button.isEnabled()
    window.close()
    app.processEvents()


def wait_for_condition(predicate, app, timeout_ms=3000):
    """Wait for a worker-thread condition while keeping Qt events flowing."""
    from PySide6.QtCore import QEventLoop, QTimer

    if predicate():
        return
    loop = QEventLoop()
    poll = QTimer()
    poll.setInterval(10)
    poll.timeout.connect(lambda: loop.quit() if predicate() else None)
    timeout = QTimer()
    timeout.setSingleShot(True)
    timeout.timeout.connect(loop.quit)
    poll.start()
    timeout.start(timeout_ms)
    loop.exec()
    poll.stop()
    timeout.stop()
    app.processEvents()
    assert predicate(), "Timed out waiting for the expected condition"


def test_repeated_game_scan_requests_do_not_start_overlapping_workers(monkeypatch):
    import threading

    entered = threading.Event()
    release = threading.Event()
    calls = []

    def slow_discovery():
        calls.append("scan")
        entered.set()
        if not release.wait(5):
            raise RuntimeError("test scan release timed out")
        return []

    monkeypatch.setattr("framesense.main.discover_installed_games", slow_discovery)
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    try:
        wait_for_condition(entered.is_set, app)
        active_thread = window._game_scan_thread

        window.refresh_games()
        window.refresh_games()
        window.refresh_games()

        assert window._game_scan_thread is active_thread
        assert not window.scan_games_button.isEnabled()
        assert len(calls) == 1
    finally:
        release.set()
        wait_for_game_scan(window, app)
        window.close()
        app.processEvents()

    assert len(calls) == 1
    assert window._game_scan_thread is None


def test_game_scan_worker_failure_restores_dashboard_controls(monkeypatch):
    def failed_discovery():
        raise RuntimeError("simulated discovery failure")

    monkeypatch.setattr("framesense.main.discover_installed_games", failed_discovery)
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_game_scan(window, app)

    assert "Library scan unavailable: simulated discovery failure" == window.games_count.text()
    assert window.scan_games_button.isEnabled()
    assert window.scan_games_button.text() == "Rescan"
    assert window.games_list.count() == 0
    assert window._game_scan_thread is None

    window.close()
    app.processEvents()



def test_close_waits_for_active_game_scan(monkeypatch):
    import threading

    entered = threading.Event()
    release = threading.Event()

    def slow_discovery():
        entered.set()
        if not release.wait(5):
            raise RuntimeError("test scan release timed out")
        return []

    monkeypatch.setattr("framesense.main.discover_installed_games", slow_discovery)
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_condition(entered.is_set, app)
    worker = window._game_scan_thread
    release_timer = threading.Timer(0.1, release.set)
    release_timer.start()

    try:
        window.close()
        assert not worker.isRunning()
    finally:
        release.set()
        release_timer.join()
        app.processEvents()


def test_stale_game_scan_finished_signal_cannot_clear_new_worker(monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_game_scan(window, app)

    class WorkerMarker:
        def isRunning(self):
            return False

    old_worker = WorkerMarker()
    new_worker = WorkerMarker()
    window._game_scan_thread = new_worker
    window.scan_games_button.setEnabled(False)

    window._on_game_scan_thread_finished(old_worker)

    assert window._game_scan_thread is new_worker
    assert not window.scan_games_button.isEnabled()

    window._game_scan_thread = None
    window.close()
    app.processEvents()


def test_game_scan_progress_and_last_success_status(monkeypatch):
    from framesense.games import GameEntry

    monkeypatch.setattr(
        "framesense.main.discover_installed_games",
        lambda: [GameEntry("Status Test", "C:/Games/StatusTest", "Steam")],
    )
    monkeypatch.setattr("framesense.main.detect_running_games", lambda entries: set())
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    wait_for_game_scan(window, app)

    assert window.scan_progress.isHidden()
    assert window.scan_status.text().startswith("Last successful scan:")
    assert window._last_game_scan_at in window.scan_status.text()

    window.close()
    app.processEvents()
