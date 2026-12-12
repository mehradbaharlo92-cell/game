"""Desktop dashboard entry point."""
from __future__ import annotations

import sys
from collections import deque

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
    QProgressBar, QVBoxLayout, QWidget,
)

from framesense.monitoring import SystemMonitor, SystemSnapshot


BG = "#090d16"
PANEL = "#111827"
PANEL_ALT = "#151f30"
BORDER = "#263247"
TEXT = "#eef3ff"
MUTED = "#8997ad"
ACCENT = "#67e8f9"
BLUE = "#6d9cff"
GREEN = "#54d6a0"


class MetricCard(QFrame):
    def __init__(self, title: str, accent: str = ACCENT) -> None:
        super().__init__()
        self.setObjectName("metricCard")
        self.setMinimumHeight(154)
        self.accent = accent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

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
        self.setObjectName("panel")
        self.cpu = deque(maxlen=60)
        self.memory = deque(maxlen=60)

    def add_sample(self, cpu: float, memory: float) -> None:
        self.cpu.append(cpu)
        self.memory.append(memory)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(22, 20, -22, -24)
        painter.setPen(QPen(BORDER, 1))
        for fraction in (0.25, 0.5, 0.75, 1.0):
            y = rect.bottom() - rect.height() * fraction
            painter.drawLine(int(rect.left()), int(y), int(rect.right()), int(y))
        self._draw_line(painter, rect, self.cpu, ACCENT)
        self._draw_line(painter, rect, self.memory, BLUE)
        painter.end()

    @staticmethod
    def _draw_line(painter: QPainter, rect, values, color: str) -> None:
        if len(values) < 2:
            return
        pen = QPen(__import__("PySide6.QtGui", fromlist=["QColor"]).QColor(color), 2)
        painter.setPen(pen)
        points = list(values)
        width = rect.width()
        for index in range(1, len(points)):
            x1 = rect.left() + width * (index - 1) / max(1, len(points) - 1)
            x2 = rect.left() + width * index / max(1, len(points) - 1)
            y1 = rect.bottom() - rect.height() * points[index - 1] / 100
            y2 = rect.bottom() - rect.height() * points[index] / 100
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.monitor = SystemMonitor()
        self.setWindowTitle("FrameSense")
        self.resize(1240, 820)
        self.setMinimumSize(980, 680)
        self._build_ui()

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
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 18)
        side.setSpacing(18)

        brand = QLabel("◈  NEXUS")
        brand.setObjectName("brand")
        side.addWidget(brand)
        side.addSpacing(18)
        side.addWidget(self._nav_label("▦   Overview", True))
        side.addWidget(self._nav_label("◉   Performance", False))
        side.addWidget(self._nav_label("⌁   Sensors", False))
        side.addWidget(self._nav_label("⚙   Settings", False))
        side.addStretch(1)

        status = QLabel("●  MONITORING ACTIVE")
        status.setObjectName("status")
        side.addWidget(status)
        version = QLabel("BUILD 0.1.0  •  READ ONLY")
        version.setObjectName("tiny")
        side.addWidget(version)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(4, 2, 4, 2)
        content_layout.setSpacing(18)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        title = QLabel("Performance overview")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Your gaming system, at a glance. Live telemetry updates every second.")
        subtitle.setObjectName("muted")
        heading.addWidget(title)
        heading.addWidget(subtitle)
        header.addLayout(heading)
        header.addStretch(1)
        self.live_badge = QLabel("●  LIVE")
        self.live_badge.setObjectName("liveBadge")
        header.addWidget(self.live_badge, alignment=Qt.AlignmentFlag.AlignVCenter)
        content_layout.addLayout(header)

        cards = QGridLayout()
        cards.setHorizontalSpacing(14)
        cards.setVerticalSpacing(14)
        self.cpu_card = MetricCard("Processor", ACCENT)
        self.gpu_card = MetricCard("Graphics", BLUE)
        self.memory_card = MetricCard("Memory", GREEN)
        self.temp_card = MetricCard("CPU temperature", "#f5b86b")
        cards.addWidget(self.cpu_card, 0, 0)
        cards.addWidget(self.gpu_card, 0, 1)
        cards.addWidget(self.memory_card, 1, 0)
        cards.addWidget(self.temp_card, 1, 1)
        content_layout.addLayout(cards)

        chart_panel = QFrame()
        chart_panel.setObjectName("panel")
        chart_layout = QVBoxLayout(chart_panel)
        chart_layout.setContentsMargins(18, 16, 18, 14)
        chart_header = QHBoxLayout()
        chart_title = QLabel("System activity")
        chart_title.setObjectName("sectionTitle")
        legend = QLabel("● CPU     ● MEMORY")
        legend.setObjectName("muted")
        chart_header.addWidget(chart_title)
        chart_header.addStretch(1)
        chart_header.addWidget(legend)
        chart_layout.addLayout(chart_header)
        self.chart = HistoryChart()
        chart_layout.addWidget(self.chart)
        content_layout.addWidget(chart_panel, 1)

        footer = QHBoxLayout()
        self.gpu_note = QLabel("GPU telemetry: checking availability…")
        self.gpu_note.setObjectName("muted")
        self.fps_note = QLabel("FPS: not connected")
        self.fps_note.setObjectName("muted")
        footer.addWidget(self.gpu_note)
        footer.addStretch(1)
        footer.addWidget(self.fps_note)
        content_layout.addLayout(footer)

        outer.addWidget(sidebar)
        outer.addWidget(content, 1)
        self.setCentralWidget(root)

    @staticmethod
    def _nav_label(text: str, active: bool) -> QLabel:
        label = QLabel(text)
        label.setObjectName("navActive" if active else "navItem")
        label.setMinimumHeight(42)
        label.setMargin(10)
        return label

    def refresh(self) -> None:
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
            self.gpu_card.update_metric("N/A", "NVIDIA telemetry unavailable")
            self.gpu_note.setText("GPU telemetry unavailable — CPU and memory monitoring remain active.")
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

        self.chart.add_sample(snapshot.cpu_percent, snapshot.memory_percent)


def apply_theme(app: QApplication) -> None:
    app.setStyleSheet(f"""
        QWidget#root {{ background: {BG}; color: {TEXT}; font-family: 'Segoe UI'; }}
        QFrame#sidebar, QFrame#panel, QFrame#metricCard {{
            background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px;
        }}
        QLabel#brand {{ color: {ACCENT}; font-size: 19px; font-weight: 800; letter-spacing: 1px; }}
        QLabel#pageTitle {{ color: {TEXT}; font-size: 27px; font-weight: 750; }}
        QLabel#sectionTitle {{ color: {TEXT}; font-size: 15px; font-weight: 700; }}
        QLabel#eyebrow {{ color: {MUTED}; font-size: 10px; font-weight: 700; letter-spacing: 1.2px; }}
        QLabel#metricValue {{ color: {TEXT}; font-size: 31px; font-weight: 750; }}
        QLabel#muted, QLabel#tiny {{ color: {MUTED}; font-size: 11px; }}
        QLabel#tiny {{ font-size: 9px; letter-spacing: 1px; }}
        QLabel#navItem {{ color: {MUTED}; font-size: 13px; border-radius: 8px; }}
        QLabel#navActive {{ color: {ACCENT}; background: {PANEL_ALT}; font-size: 13px; font-weight: 700; border-radius: 8px; }}
        QLabel#status {{ color: {GREEN}; font-size: 10px; font-weight: 700; }}
        QLabel#liveBadge {{ color: {ACCENT}; background: #102b35; border: 1px solid #1d5260; padding: 8px 12px; border-radius: 9px; font-size: 10px; font-weight: 800; }}
    """)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FrameSense")
    apply_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
