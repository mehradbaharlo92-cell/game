from types import SimpleNamespace

import psutil

from framesense.monitoring import SystemMonitor, SystemSnapshot


def test_snapshot_serializes_all_monitoring_fields():
    snapshot = SystemSnapshot(
        timestamp="2026-12-12T12:00:00+00:00",
        cpu_percent=12.5,
        memory_percent=40.0,
        memory_used_gb=8.0,
        memory_total_gb=20.0,
        cpu_temperature_c=None,
        gpu_name=None,
        gpu_percent=None,
        gpu_memory_used_mb=None,
        gpu_memory_total_mb=None,
        gpu_temperature_c=None,
        gpu_error="GPU telemetry unavailable",
    )
    data = snapshot.to_dict()
    assert data["cpu_percent"] == 12.5
    assert data["memory_percent"] == 40.0
    assert data["gpu_name"] is None
    assert data["gpu_error"] == "GPU telemetry unavailable"


def test_monitor_snapshot_is_available_without_nvidia(monkeypatch):
    monkeypatch.setattr(SystemMonitor, "_initialize_nvidia", lambda self: None)
    monkeypatch.setattr(SystemMonitor, "_cpu_temperature", staticmethod(lambda: None))
    monkeypatch.setattr(psutil, "virtual_memory", lambda: SimpleNamespace(
        percent=37.5, total=16 * 1024**3, available=10 * 1024**3
    ))
    monkeypatch.setattr(psutil, "cpu_percent", lambda interval=None: 18.0)
    monitor = SystemMonitor()
    monitor._gpu_error = "NVML not installed"
    snapshot = monitor.snapshot()
    assert snapshot.cpu_percent == 18.0
    assert snapshot.memory_percent == 37.5
    assert snapshot.gpu_percent is None
    assert snapshot.gpu_error == "NVML not installed"


def test_cpu_temperature_handles_unsupported_platform(monkeypatch):
    # psutil does not expose sensors_temperatures() on every platform (notably Windows).
    monkeypatch.setattr(psutil, "sensors_temperatures", lambda: {}, raising=False)
    assert SystemMonitor._cpu_temperature() is None


def test_close_is_safe_without_gpu_provider():
    monitor = SystemMonitor.__new__(SystemMonitor)
    monitor._nvml = None
    monitor._gpu_handle = None
    monitor.close()
    assert monitor._nvml is None


def test_close_shuts_down_initialized_nvml():
    calls = []
    fake_nvml = SimpleNamespace(nvmlShutdown=lambda: calls.append("shutdown"))
    monitor = SystemMonitor.__new__(SystemMonitor)
    monitor._nvml = fake_nvml
    monitor._gpu_handle = object()
    monitor.close()
    assert calls == ["shutdown"]
    assert monitor._nvml is None
    assert monitor._gpu_handle is None


def test_cpu_temperature_does_not_mislabel_non_cpu_sensors(monkeypatch):
    monkeypatch.setattr(
        psutil,
        "sensors_temperatures",
        lambda: {
            "nvme": [SimpleNamespace(label="Composite", current=48.0)],
            "acpi": [SimpleNamespace(label="Ambient", current=31.0)],
        },
        raising=False,
    )
    assert SystemMonitor._cpu_temperature() is None


def test_cpu_temperature_uses_cpu_label_when_available(monkeypatch):
    monkeypatch.setattr(
        psutil,
        "sensors_temperatures",
        lambda: {
            "nvme": [SimpleNamespace(label="Composite", current=48.0)],
            "coretemp": [SimpleNamespace(label="Package id 0", current=72.5)],
        },
        raising=False,
    )
    assert SystemMonitor._cpu_temperature() == 72.5
