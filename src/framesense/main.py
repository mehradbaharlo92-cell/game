"""Desktop dashboard entry point."""
from __future__ import annotations

import sys
from pathlib import Path
from collections import deque
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QThread, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
    QProgressBar, QPushButton, QLineEdit, QListWidget, QListWidgetItem, QStackedWidget, QVBoxLayout, QWidget,
)

from framesense.monitoring import SystemMonitor, SystemSnapshot
from framesense.presentmon import PresentMonProvider, find_running_game_process
from framesense._version import __version__
from framesense.games import detect_running_games, discover_installed_games
from framesense.hardware import collect_graphics_adapters, collect_hardware_info


BG = "#090d16"
PANEL = "#111827"
PANEL_ALT = "#151f30"
BORDER = "#263247"
TEXT = "#eef3ff"
MUTED = "#8997ad"
ACCENT = "#67e8f9"
BLUE = "#6d9cff"
GREEN = "#54d6a0"


def _asset_path(name: str) -> Path:
    """Resolve bundled assets in source and PyInstaller builds."""
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return bundle_root / "assets" / name


class MetricCard(QFrame):
    def __init__(self, title: str, accent: str = ACCENT) -> None:
        super().__init__()
        self.setObjectName("metricCard")
        self.setMinimumHeight(154)
        self.accent = accent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        accent_line = QFrame()
        accent_line.setFixedHeight(3)
        accent_line.setStyleSheet(f"background: {accent}; border: 0; border-radius: 1px;")
        layout.addWidget(accent_line)

        self.title = QLabel(title.upper())
        self.title.setObjectName("eyebrow")
        self.value = QLabel("—")
        self.value.setObjectName("metricValue")
        self.detail = QLabel("Waiting for telemetry")
        self.detail.setObjectName("muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(5)
        self.bar.setStyleSheet(
            f"QProgressBar{{background:{BORDER};border:0;border-radius:2px;}}"
            f"QProgressBar::chunk{{background:{accent};border-radius:2px;}}"
        )
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.detail)
        layout.addStretch(1)
        layout.addWidget(self.bar)

    def update_metric(self, value: str, detail: str, percent: float | None = None) -> None:
        self.value.setText(value)
        self.detail.setText(detail)
        self.bar.setVisible(percent is not None)
        if percent is not None:
            self.bar.setValue(max(0, min(100, round(percent))))


class HistoryChart(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(230)
        self.setObjectName("historyChart")
        self.cpu = deque(maxlen=60)
        self.memory = deque(maxlen=60)
        self.gpu = deque(maxlen=60)

    def add_sample(self, cpu: float, memory: float, gpu: float | None = None) -> None:
        self.cpu.append(cpu)
        self.memory.append(memory)
        self.gpu.append(gpu)
        legend = getattr(self, "gpu_legend", None)
        if legend is not None:
            legend.setVisible(any(value is not None for value in self.gpu))
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(22, 20, -22, -24)
        painter.setPen(QPen(QColor(BORDER), 1))
        for fraction in (0.25, 0.5, 0.75, 1.0):
            y = rect.bottom() - rect.height() * fraction
            painter.drawLine(int(rect.left()), int(y), int(rect.right()), int(y))
        self._draw_line(painter, rect, self.cpu, ACCENT)
        self._draw_line(painter, rect, self.memory, BLUE)
        gpu_values = list(self.gpu)
        if any(value is not None for value in gpu_values):
            self._draw_line(painter, rect, gpu_values, GREEN)
        painter.end()

    @staticmethod
    def _draw_line(painter: QPainter, rect, values, color: str) -> None:
        if len(values) < 2:
            return
        pen = QPen(QColor(color), 2)
        painter.setPen(pen)
        points = list(values)
        width = rect.width()
        for index in range(1, len(points)):
            previous, current = points[index - 1], points[index]
            if previous is None or current is None:
                continue
            x1 = rect.left() + width * (index - 1) / max(1, len(points) - 1)
            x2 = rect.left() + width * index / max(1, len(points) - 1)
            y1 = rect.bottom() - rect.height() * previous / 100
            y2 = rect.bottom() - rect.height() * current / 100
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))


class GameScanThread(QThread):
    """Discover installed and running games without blocking the GUI thread."""

    completed = Signal(object, object)
    failed = Signal(str)

    def run(self) -> None:
        try:
            games = discover_installed_games()
            running_paths = detect_running_games(games)
            self.completed.emit(games, running_paths)
        except Exception as exc:
            self.failed.emit(str(exc)[:160])


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.monitor = SystemMonitor()
        self.presentmon = PresentMonProvider()
        self.graphics_adapters = []
        self.setWindowTitle("FrameSense")
        icon_path = _asset_path("framesense.png")
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1240, 820)
        self.setMinimumSize(980, 680)
        self._build_ui()
        self.statusBar().showMessage("LOCAL MONITORING  •  READ ONLY  •  READY")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()


    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        outer = QHBoxLayout(root)
        outer.setContentsMargins(22, 22, 22, 22)
        outer.setSpacing(18)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(224)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 18)
        side.setSpacing(9)

        brand = QLabel("◈  FRAMESENSE")
        brand.setObjectName("brand")
        side.addWidget(brand)
        side.addSpacing(22)
        workspace_label = QLabel("WORKSPACE")
        workspace_label.setObjectName("sideSection")
        side.addWidget(workspace_label)

        self.pages = QStackedWidget()
        self.nav_buttons = []
        nav_items = [
            ("▦   Overview", 0), ("◉   Performance", 1),
            ("⌁   Hardware", 2), ("▣   Games", 3), ("⚙   Settings", 4),
        ]
        for label, index in nav_items:
            button = QPushButton(label)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setObjectName("navActive" if index == 0 else "navItem")
            button.setMinimumHeight(44)
            button.clicked.connect(lambda checked=False, i=index: self.show_page(i))
            side.addWidget(button)
            self.nav_buttons.append(button)

        side.addSpacing(16)
        system_label = QLabel("SYSTEM")
        system_label.setObjectName("sideSection")
        side.addWidget(system_label)
        side.addStretch(1)
        status = QLabel("●  MONITORING ACTIVE")
        status.setObjectName("status")
        side.addWidget(status)
        privacy = QLabel("LOCAL MONITORING  •  NO CLOUD")
        privacy.setObjectName("tiny")
        side.addWidget(privacy)
        version = QLabel(f"BUILD {__version__}  •  READ ONLY")
        version.setObjectName("tiny")
        side.addWidget(version)

        self.cpu_card = MetricCard("Processor", ACCENT)
        self.gpu_card = MetricCard("Graphics", BLUE)
        self.memory_card = MetricCard("Memory", GREEN)
        self.temp_card = MetricCard("CPU temperature", "#f5b86b")
        self.chart = HistoryChart()

        overview = QWidget()
        overview_layout = QVBoxLayout(overview)
        overview_layout.setContentsMargins(4, 2, 4, 2)
        overview_layout.setSpacing(16)
        self._add_page_header(overview_layout, "Performance overview",
            "Live system telemetry, refreshed every second.", "LIVE TELEMETRY")
        cards = QGridLayout()
        cards.setHorizontalSpacing(14)
        cards.setVerticalSpacing(14)
        cards.addWidget(self.cpu_card, 0, 0)
        cards.addWidget(self.gpu_card, 0, 1)
        cards.addWidget(self.memory_card, 1, 0)
        cards.addWidget(self.temp_card, 1, 1)
        overview_layout.addLayout(cards)
        overview_layout.addWidget(self._chart_panel(self.chart, "System activity"), 1)
        self.gpu_note = QLabel("GPU telemetry: checking availability…")
        self.gpu_note.setObjectName("muted")
        self.fps_note = QLabel("FPS capture: not connected")
        self.fps_note.setObjectName("muted")
        foot = QHBoxLayout()
        foot.addWidget(self.gpu_note)
        foot.addStretch(1)
        foot.addWidget(self.fps_note)
        overview_layout.addLayout(foot)
        self.pages.addWidget(overview)

        performance = QWidget()
        performance_layout = QVBoxLayout(performance)
        performance_layout.setContentsMargins(4, 2, 4, 2)
        performance_layout.setSpacing(16)
        self._add_page_header(performance_layout, "Performance",
            "Live CPU, memory, and available GPU utilization history.", "LIVE TELEMETRY")
        self.performance_chart = HistoryChart()
        performance_layout.addWidget(self._chart_panel(self.performance_chart, "Live utilization history"), 1)
        self.performance_summary = QLabel("Collecting the first samples…")
        self.performance_summary.setObjectName("muted")
        performance_layout.addWidget(self.performance_summary)
        self.pages.addWidget(performance)

        hardware = QWidget()
        hardware_layout = QVBoxLayout(hardware)
        hardware_layout.setContentsMargins(4, 2, 4, 2)
        hardware_layout.setSpacing(14)
        self._add_page_header(hardware_layout, "Hardware sensors",
            "Sensor readings are shown only when supported by your system.", "SENSOR INVENTORY")
        self.hardware_details = QLabel("Waiting for hardware telemetry…")
        self.hardware_details.setObjectName("infoPanel")
        self.hardware_details.setWordWrap(True)
        self.hardware_details.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        hardware_layout.addWidget(self.hardware_details)
        self.hardware_inventory = QLabel("Loading hardware inventory…")
        self.hardware_inventory.setObjectName("infoPanel")
        self.hardware_inventory.setWordWrap(True)
        self.hardware_inventory.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        hardware_layout.addWidget(self.hardware_inventory, 1)
        self.pages.addWidget(hardware)
        self.refresh_hardware_inventory()

        games = QWidget()
        games_layout = QVBoxLayout(games)
        games_layout.setContentsMargins(4, 2, 4, 2)
        self._add_page_header(games_layout, "Game library",
            "Installed titles detected from supported game launchers.", "GAME LIBRARY")
        self.games_search = QLineEdit()
        self.games_search.setObjectName("gamesSearch")
        self.games_search.setPlaceholderText("Search your library…")
        self.games_search.setClearButtonEnabled(True)
        self.games_search.textChanged.connect(self._render_games)
        games_layout.addWidget(self.games_search)
        games_toolbar = QHBoxLayout()
        self.games_count = QLabel("Game libraries not scanned")
        self.games_count.setObjectName("muted")
        self.scan_games_button = QPushButton("Scan game libraries")
        self.scan_games_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scan_games_button.clicked.connect(self.refresh_games)
        games_toolbar.addWidget(self.games_count)
        games_toolbar.addStretch(1)
        games_toolbar.addWidget(self.scan_games_button)
        games_layout.addLayout(games_toolbar)
        self.scan_progress = QProgressBar()
        self.scan_progress.setObjectName("scanProgress")
        self.scan_progress.setRange(0, 0)
        self.scan_progress.setTextVisible(False)
        self.scan_progress.setFixedHeight(4)
        self.scan_progress.hide()
        self.scan_status = QLabel("Game library has not been scanned yet.")
        self.scan_status.setObjectName("muted")
        games_layout.addWidget(self.scan_progress)
        games_layout.addWidget(self.scan_status)
        library_content = QHBoxLayout()
        library_content.setSpacing(14)
        self.games_list = QListWidget()
        self.games_list.setObjectName("infoPanel")
        self.games_list.currentItemChanged.connect(self._show_game_details)
        library_content.addWidget(self.games_list, 3)
        details_panel = QFrame()
        details_panel.setObjectName("panel")
        details_panel.setMinimumWidth(250)
        details_layout = QVBoxLayout(details_panel)
        details_layout.setContentsMargins(18, 18, 18, 18)
        details_layout.setSpacing(10)
        details_heading = QLabel("GAME DETAILS")
        details_heading.setObjectName("eyebrow")
        self.game_detail_name = QLabel("Select a game")
        self.game_detail_name.setObjectName("sectionTitle")
        self.game_detail_name.setWordWrap(True)
        self.game_detail_status = QLabel("Choose a title from your library.")
        self.game_detail_status.setObjectName("muted")
        self.game_detail_source = QLabel("LAUNCHER\\n—")
        self.game_detail_source.setObjectName("detailValue")
        self.game_detail_path = QLabel("INSTALL LOCATION\\n—")
        self.game_detail_path.setObjectName("detailPath")
        self.game_detail_path.setWordWrap(True)
        self.game_detail_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.copy_game_path_button = QPushButton("Copy install path")
        self.copy_game_path_button.setEnabled(False)
        self.copy_game_path_button.clicked.connect(self._copy_selected_game_path)
        details_layout.addWidget(details_heading)
        details_layout.addSpacing(8)
        details_layout.addWidget(self.game_detail_name)
        details_layout.addWidget(self.game_detail_status)
        details_layout.addSpacing(12)
        details_layout.addWidget(self.game_detail_source)
        details_layout.addWidget(self.game_detail_path, 1)
        details_layout.addWidget(self.copy_game_path_button)
        self.fps_value = QLabel("— FPS  •  — ms")
        self.fps_value.setObjectName("metricValue")
        self.fps_status = QLabel(self.presentmon.status)
        self.fps_status.setObjectName("muted")
        self.fps_status.setWordWrap(True)
        self.fps_track_button = QPushButton("Track running game")
        self.fps_track_button.setEnabled(self.presentmon.available)
        self.fps_track_button.clicked.connect(self.toggle_fps_tracking)
        details_layout.addSpacing(14)
        details_layout.addWidget(QLabel("LIVE FRAME METRICS"))
        details_layout.addWidget(self.fps_value)
        details_layout.addWidget(self.fps_status)
        details_layout.addWidget(self.fps_track_button)
        library_content.addWidget(details_panel, 2)
        games_layout.addLayout(library_content, 1)
        self.pages.addWidget(games)
        self.refresh_games()

        settings = QWidget()
        settings_layout = QVBoxLayout(settings)
        settings_layout.setContentsMargins(4, 2, 4, 2)
        self._add_page_header(settings_layout, "Settings",
            "Application status and current monitoring configuration.", "APP CONFIG")
        settings_panel = QLabel(
            "MONITORING INTERVAL     1 second\n\n"
            "DATA COLLECTION          Read-only\n\n"
            "WINDOWS CHANGES          Disabled\n\n"
            "OVERCLOCKING              Not supported\n\n"
            "FPS PROVIDER              Not connected\n\n"
            "FrameSense will ask for confirmation before any future action "
            "that changes system settings."
        )
        settings_panel.setObjectName("infoPanel")
        settings_panel.setWordWrap(True)
        settings_panel.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        settings_layout.addWidget(settings_panel, 1)
        self.pages.addWidget(settings)

        outer.addWidget(sidebar)
        outer.addWidget(self.pages, 1)
        self.setCentralWidget(root)

    @staticmethod
    def _add_page_header(layout: QVBoxLayout, title_text: str, subtitle_text: str, badge_text: str) -> None:
        header = QHBoxLayout()
        header.setSpacing(12)
        title_group = QVBoxLayout()
        title_group.setSpacing(5)
        title = QLabel(title_text)
        title.setObjectName("pageTitle")
        subtitle = QLabel(subtitle_text)
        subtitle.setObjectName("muted")
        title_group.addWidget(title)
        title_group.addWidget(subtitle)
        header.addLayout(title_group)
        header.addStretch(1)
        badge = QLabel(f"●  {badge_text}")
        badge.setObjectName("liveBadge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

    @staticmethod
    def _chart_panel(chart: HistoryChart, title_text: str) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 14)
        title = QLabel(title_text)
        title.setObjectName("sectionTitle")
        legend = QHBoxLayout()
        cpu_key = QLabel("● CPU")
        cpu_key.setObjectName("legendCpu")
        memory_key = QLabel("● MEMORY")
        memory_key.setObjectName("legendMemory")
        gpu_key = QLabel("● GPU")
        gpu_key.setObjectName("legendGpu")
        gpu_key.setVisible(False)
        chart.gpu_legend = gpu_key
        legend.addWidget(cpu_key)
        legend.addWidget(memory_key)
        legend.addWidget(gpu_key)
        row = QHBoxLayout()
        row.addWidget(title)
        row.addStretch(1)
        row.addLayout(legend)
        layout.addLayout(row)
        layout.addWidget(chart)
        return panel

    def refresh_hardware_inventory(self) -> None:
        try:
            info = collect_hardware_info()
            adapters = collect_graphics_adapters()
            self.graphics_adapters = adapters
            physical = str(info.physical_cores) if info.physical_cores is not None else "Unavailable"
            graphics = "\n".join(
                f"{adapter.vendor}  •  {adapter.name}" for adapter in adapters
            ) or "No adapters detected through Windows device inventory"
            self.hardware_inventory.setText(
                f"PROCESSOR\n{info.processor}\n\n"
                f"CPU CORES\n{physical} physical / {info.logical_cores} logical\n\n"
                f"GRAPHICS ADAPTERS\n{graphics}\n\n"
                f"OPERATING SYSTEM\n{info.operating_system}\n\n"
                f"ARCHITECTURE\n{info.architecture}\n\n"
                f"INSTALLED MEMORY\n{info.total_memory_gb:.2f} GB"
            )
        except Exception as exc:
            self.graphics_adapters = []
            self.hardware_inventory.setText(f"Hardware inventory unavailable: {str(exc)[:140]}")

    def refresh_games(self) -> None:
        """Start a single background scan; repeated clicks cannot queue scans."""
        thread = getattr(self, "_game_scan_thread", None)
        if thread is not None and thread.isRunning():
            return

        self.scan_games_button.setEnabled(False)
        self.scan_games_button.setText("Scanning…")
        self.games_count.setText("Scanning Steam and Epic Games libraries…")
        self.scan_status.setText("Searching supported launcher libraries…")
        self.scan_progress.show()
        thread = GameScanThread(self)
        self._game_scan_thread = thread
        thread.completed.connect(self._on_game_scan_completed)
        thread.failed.connect(self._on_game_scan_failed)
        thread.finished.connect(
            lambda worker=thread: self._on_game_scan_thread_finished(worker)
        )
        thread.start()

    def _on_game_scan_completed(self, games, running_paths) -> None:
        self._games = games
        self._running_game_paths = running_paths
        self._last_game_scan_at = datetime.now().astimezone().strftime("%H:%M:%S")
        self.scan_status.setText(f"Last successful scan: {self._last_game_scan_at} local time")
        self._render_games()

    def _on_game_scan_failed(self, message: str) -> None:
        self.games_count.setText(f"Library scan unavailable: {message}")
        self.scan_status.setText("Scan failed. Your existing library data was not refreshed.")
        self.games_list.clear()
        self._show_game_details(None)

    def _on_game_scan_thread_finished(self, worker) -> None:
        """Release only the worker that emitted this finished signal."""
        if self._game_scan_thread is not worker:
            return
        self.scan_progress.hide()
        self.scan_games_button.setText("Rescan")
        self.scan_games_button.setEnabled(True)
        self._game_scan_thread = None

    def _show_game_details(self, current, previous=None) -> None:
        if current is None:
            self.game_detail_name.setText("Select a game")
            self.game_detail_status.setText("Choose a title from your library.")
            self.game_detail_source.setText("LAUNCHER\\n—")
            self.game_detail_path.setText("INSTALL LOCATION\\n—")
            self.copy_game_path_button.setEnabled(False)
            return
        install_path = current.data(Qt.ItemDataRole.UserRole)
        game = next((entry for entry in getattr(self, "_games", []) if entry.install_dir == install_path), None)
        if game is None:
            return
        is_running = str(Path(game.install_dir).resolve()).casefold() in getattr(self, "_running_game_paths", set())
        self.game_detail_name.setText(game.name)
        self.game_detail_status.setText("● RUNNING NOW" if is_running else "● INSTALLED")
        self.game_detail_source.setText(f"LAUNCHER\\n{game.source}")
        self.game_detail_path.setText(f"INSTALL LOCATION\\n{game.install_dir}")
        self.copy_game_path_button.setEnabled(True)

    def toggle_fps_tracking(self) -> None:
        if self.presentmon.is_tracking:
            self.presentmon.stop_tracking()
            self.fps_track_button.setText("Track running game")
            self.fps_value.setText("— FPS  •  — ms")
            self.fps_status.setText("Frame capture stopped.")
            return

        current = self.games_list.currentItem()
        if current is None:
            self.fps_status.setText("Select a game from your library first.")
            return
        install_path = current.data(Qt.ItemDataRole.UserRole)
        process = find_running_game_process(install_path)
        if process is None:
            self.fps_status.setText("No running process found inside this game's install folder.")
            return
        process_id, process_name = process
        if self.presentmon.start_tracking(process_id):
            self.fps_track_button.setText("Stop frame capture")
            self.fps_status.setText(f"Tracking {process_name} (PID {process_id})…")
        else:
            self.fps_status.setText(self.presentmon.status)

    def _copy_selected_game_path(self) -> None:
        current = self.games_list.currentItem()
        if current is None:
            return
        install_path = current.data(Qt.ItemDataRole.UserRole)
        if install_path:
            QApplication.clipboard().setText(install_path)
            self.statusBar().showMessage("INSTALL PATH COPIED", 3000)

    def _render_games(self, query: str = "") -> None:
        games = getattr(self, "_games", [])
        running_paths = getattr(self, "_running_game_paths", set())
        normalized_query = query.strip().casefold()
        visible_games = [
            game for game in games
            if not normalized_query or normalized_query in game.name.casefold()
            or normalized_query in game.source.casefold()
            or normalized_query in game.install_dir.casefold()
        ]
        running_count = sum(
            str(Path(game.install_dir).resolve()).casefold() in running_paths
            for game in games
        )
        self.games_list.clear()
        for game in visible_games:
            is_running = str(Path(game.install_dir).resolve()).casefold() in running_paths
            state = "● RUNNING" if is_running else "INSTALLED"
            item = QListWidgetItem(f"{game.name}\\n{game.source}  •  {state}")
            item.setToolTip(f"Install location\\n{game.install_dir}")
            item.setStatusTip(game.install_dir)
            item.setData(Qt.ItemDataRole.UserRole, game.install_dir)
            self.games_list.addItem(item)
        if visible_games:
            self.games_list.setCurrentRow(0)
        else:
            self._show_game_details(None)
        if not visible_games:
            if games:
                empty_text = "No games match your search\\nTry another title, launcher, or install path."
            else:
                empty_text = "No supported games detected\\nInstall a game through Steam or Epic Games, then rescan."
            empty = QListWidgetItem(empty_text)
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.games_list.addItem(empty)
        total = len(games)
        shown = len(visible_games)
        if total:
            self.games_count.setText(
                f"{total} installed  •  {running_count} running  •  showing {shown}"
            )
        else:
            self.games_count.setText("No games found in supported launchers")

    def show_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for position, button in enumerate(self.nav_buttons):
            button.setObjectName("navActive" if position == index else "navItem")
            button.style().unpolish(button)
            button.style().polish(button)

    def closeEvent(self, event) -> None:
        self.timer.stop()
        thread = getattr(self, "_game_scan_thread", None)
        if thread is not None and thread.isRunning():
            thread.wait()
        self.presentmon.close()
        self.monitor.close()
        super().closeEvent(event)

    def refresh(self) -> None:
        if self.presentmon.is_tracking:
            metrics = self.presentmon.poll()
            if metrics is not None:
                fps, frame_time = metrics
                self.fps_value.setText(f"{fps:.0f} FPS  •  {frame_time:.2f} ms")
            self.fps_status.setText(self.presentmon.status)
            if not self.presentmon.is_tracking:
                self.fps_track_button.setText("Track running game")
        elif not self.presentmon.available:
            self.fps_status.setText(self.presentmon.status)
        snapshot: SystemSnapshot = self.monitor.snapshot()
        self.cpu_card.update_metric(
            f"{snapshot.cpu_percent:.0f}%",
            "Total processor utilization",
            snapshot.cpu_percent,
        )
        self.memory_card.update_metric(
            f"{snapshot.memory_percent:.0f}%",
            f"{snapshot.memory_used_gb:.1f} GB used of {snapshot.memory_total_gb:.1f} GB",
            snapshot.memory_percent,
        )

        if snapshot.gpu_percent is None:
            adapter_names = ", ".join(adapter.name for adapter in self.graphics_adapters)
            if adapter_names:
                self.gpu_card.update_metric("DETECTED", adapter_names[:64])
                self.gpu_note.setText(
                    "Graphics hardware detected; live utilization requires a supported vendor telemetry provider."
                )
            else:
                self.gpu_card.update_metric(
                    "N/A", (snapshot.gpu_error or "GPU telemetry provider unavailable")[:64]
                )
                self.gpu_note.setText(
                    "GPU telemetry unavailable — CPU and memory monitoring remain active."
                )
        else:
            self.gpu_card.update_metric(
                f"{snapshot.gpu_percent:.0f}%",
                snapshot.gpu_name or "GPU utilization",
                snapshot.gpu_percent,
            )
            self.gpu_note.setText(f"GPU: {snapshot.gpu_name or 'NVIDIA device'}")

        if snapshot.cpu_temperature_c is None:
            self.temp_card.update_metric("N/A", "Temperature sensor not exposed by this system")
        else:
            self.temp_card.update_metric(
                f"{snapshot.cpu_temperature_c:.0f} °C",
                "Reported by the system sensor",
            )

        self.chart.add_sample(snapshot.cpu_percent, snapshot.memory_percent, snapshot.gpu_percent)
        self.performance_chart.add_sample(snapshot.cpu_percent, snapshot.memory_percent, snapshot.gpu_percent)
        updated_at = datetime.fromisoformat(snapshot.timestamp).astimezone().strftime("%H:%M:%S")
        gpu_summary = (
            f"GPU: {snapshot.gpu_percent:.1f}%"
            if snapshot.gpu_percent is not None else "GPU: unavailable"
        )
        self.performance_summary.setText(
            f"CPU: {snapshot.cpu_percent:.1f}%    •    "
            f"Memory: {snapshot.memory_percent:.1f}%    •    "
            f"{gpu_summary}    •    Updated: {updated_at} local time"
        )
        self.statusBar().showMessage(
            f"MONITORING ACTIVE  •  LAST UPDATE {updated_at}  •  ALL DATA STAYS LOCAL"
        )
        cpu_temp = "Unavailable" if snapshot.cpu_temperature_c is None else f"{snapshot.cpu_temperature_c:.0f} °C"
        gpu_temp = "Unavailable" if snapshot.gpu_temperature_c is None else f"{snapshot.gpu_temperature_c:.0f} °C"
        gpu_memory = "Unavailable"
        if snapshot.gpu_memory_used_mb is not None and snapshot.gpu_memory_total_mb is not None:
            gpu_memory = f"{snapshot.gpu_memory_used_mb:.0f} / {snapshot.gpu_memory_total_mb:.0f} MB"
        gpu_util = "Unavailable" if snapshot.gpu_percent is None else f"{snapshot.gpu_percent:.1f}%"
        adapter_names = ", ".join(adapter.name for adapter in self.graphics_adapters)
        graphics_name = snapshot.gpu_name or adapter_names or "No graphics adapter detected"
        self.hardware_details.setText(
            f"PROCESSOR UTILIZATION     {snapshot.cpu_percent:.1f}%\n\n"
            f"PROCESSOR TEMPERATURE     {cpu_temp}\n\n"
            f"MEMORY                     {snapshot.memory_used_gb:.2f} / {snapshot.memory_total_gb:.2f} GB\n\n"
            f"GRAPHICS ADAPTER           {graphics_name}\n\n"
            f"GPU UTILIZATION            {gpu_util}\n\n"
            f"GPU TEMPERATURE            {gpu_temp}\n\n"
            f"GPU MEMORY                 {gpu_memory}"
        )


def apply_theme(app: QApplication) -> None:
    app.setStyleSheet(f"""
        QWidget#root {{ background: {BG}; color: {TEXT}; font-family: 'Segoe UI'; }}
        QFrame#sidebar, QFrame#panel, QFrame#metricCard {{
            background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px;
        }}
        QLabel#brand {{ color: {ACCENT}; font-size: 19px; font-weight: 800; letter-spacing: 1px; }}
        QLabel#sideSection {{ color: {MUTED}; font-size: 9px; font-weight: 800; letter-spacing: 1.6px; padding: 5px 9px; }}
        QLabel#status {{ padding: 9px 10px; background: #10251f; border: 1px solid #214538; border-radius: 8px; }}
        QLabel#pageTitle {{ color: {TEXT}; font-size: 27px; font-weight: 750; }}
        QLabel#sectionTitle {{ color: {TEXT}; font-size: 15px; font-weight: 700; }}
        QLabel#eyebrow {{ color: {MUTED}; font-size: 10px; font-weight: 700; letter-spacing: 1.2px; }}
        QLabel#metricValue {{ color: {TEXT}; font-size: 31px; font-weight: 750; }}
        QLabel#muted, QLabel#tiny {{ color: {MUTED}; font-size: 11px; }}
        QLabel#tiny {{ font-size: 9px; letter-spacing: 1px; }}
        QPushButton#navItem {{ color: {MUTED}; background: transparent; border: 0; text-align: left; padding: 10px; font-size: 13px; border-radius: 8px; }}
        QPushButton#navItem:hover {{ color: {TEXT}; background: {PANEL_ALT}; }}
        QPushButton#navActive {{ color: {ACCENT}; background: {PANEL_ALT}; border: 1px solid {BORDER}; text-align: left; padding: 10px; font-size: 13px; font-weight: 700; border-radius: 8px; }}
        QLabel#infoPanel, QListWidget#infoPanel {{ color: {TEXT}; background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; padding: 14px; font-size: 13px; }}
        QListWidget#infoPanel {{ outline: 0; }}
        QProgressBar#scanProgress {{ background: {BORDER}; border: 0; border-radius: 2px; }}
        QProgressBar#scanProgress::chunk {{ background: {ACCENT}; border-radius: 2px; }}
        QLineEdit#gamesSearch {{ color: {TEXT}; background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; padding: 11px 14px; selection-background-color: {ACCENT}; }}
        QLineEdit#gamesSearch:focus {{ border-color: {ACCENT}; }}
        QListWidget#infoPanel::item {{ padding: 10px 8px; border-bottom: 1px solid {BORDER}; }}
        QListWidget#infoPanel::item:selected {{ color: {ACCENT}; background: {PANEL_ALT}; }}
        QLabel#status {{ color: {GREEN}; font-size: 10px; font-weight: 700; }}
        QLabel#liveBadge {{ color: {ACCENT}; background: #102b35; border: 1px solid #1d5260; padding: 8px 12px; border-radius: 9px; font-size: 10px; font-weight: 800; }}
        QLabel#legendCpu {{ color: {ACCENT}; font-size: 10px; font-weight: 700; }}
        QLabel#legendMemory {{ color: {BLUE}; font-size: 10px; font-weight: 700; }}
        QLabel#legendGpu {{ color: {GREEN}; font-size: 10px; font-weight: 700; }}
        QLabel#detailValue {{ color: {TEXT}; font-size: 13px; font-weight: 700; }}
        QLabel#detailPath {{ color: {MUTED}; font-size: 11px; }}
        QFrame#historyChart {{ background: transparent; border: 0; }}
        QFrame#metricCard {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {PANEL}, stop:1 {PANEL_ALT}); }}
        QFrame#metricCard:hover {{ border: 1px solid #3b536f; }}
        QPushButton {{ color: {TEXT}; background: {PANEL_ALT}; border: 1px solid {BORDER}; border-radius: 9px; padding: 9px 14px; font-weight: 650; }}
        QPushButton:hover {{ border-color: {ACCENT}; color: {ACCENT}; }}
        QPushButton:disabled {{ color: {MUTED}; background: {PANEL}; }}
        QScrollBar:vertical {{ background: {BG}; width: 9px; margin: 4px; }}
        QScrollBar::handle:vertical {{ background: {BORDER}; min-height: 28px; border-radius: 4px; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QStatusBar {{ color: {MUTED}; background: {BG}; border-top: 1px solid {BORDER}; font-size: 10px; padding: 5px 8px; }}
        QToolTip {{ color: {TEXT}; background: {PANEL_ALT}; border: 1px solid {BORDER}; padding: 6px; }}
    """)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FrameSense")
    icon_path = _asset_path("framesense.png")
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))
    apply_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
