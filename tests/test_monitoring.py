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


def test_nvidia_provider_initializes_and_reads_metrics(monkeypatch):
    import sys

    calls = []
    handle = object()
    fake_nvml = SimpleNamespace(
        NVML_TEMPERATURE_GPU=0,
        nvmlInit=lambda: calls.append("init"),
        nvmlDeviceGetHandleByIndex=lambda index: handle,
        nvmlDeviceGetName=lambda device: b"Test NVIDIA GPU",
        nvmlDeviceGetUtilizationRates=lambda device: SimpleNamespace(gpu=63, memory=41),
        nvmlDeviceGetMemoryInfo=lambda device: SimpleNamespace(
            used=2 * 1024**3, total=8 * 1024**3
        ),
        nvmlDeviceGetTemperature=lambda device, sensor: 67,
        nvmlShutdown=lambda: calls.append("shutdown"),
    )
    monkeypatch.setitem(sys.modules, "pynvml", fake_nvml)

    monitor = SystemMonitor()
    assert monitor._gpu_name == "Test NVIDIA GPU"
    assert monitor._gpu_error is None
    assert monitor._gpu_metrics() == (
        "Test NVIDIA GPU", 63.0, 2048.0, 8192.0, 67.0
    )
    monitor.close()
    assert calls == ["init", "shutdown"]


def test_nvidia_provider_shuts_down_if_device_discovery_fails(monkeypatch):
    import sys

    calls = []
    fake_nvml = SimpleNamespace(
        nvmlInit=lambda: calls.append("init"),
        nvmlDeviceGetHandleByIndex=lambda index: (_ for _ in ()).throw(
            RuntimeError("device unavailable")
        ),
        nvmlShutdown=lambda: calls.append("shutdown"),
    )
    monkeypatch.setitem(sys.modules, "pynvml", fake_nvml)

    monitor = SystemMonitor()
    assert monitor._nvml is None
    assert monitor._gpu_handle is None
    assert "device unavailable" in monitor._gpu_error
    assert calls == ["init", "shutdown"]


def test_nvidia_temperature_failure_does_not_discard_other_metrics(monkeypatch):
    import sys

    fake_nvml = SimpleNamespace(
        NVML_TEMPERATURE_GPU=0,
        nvmlInit=lambda: None,
        nvmlDeviceGetHandleByIndex=lambda index: object(),
        nvmlDeviceGetName=lambda device: "Test NVIDIA GPU",
        nvmlDeviceGetUtilizationRates=lambda device: SimpleNamespace(gpu=52),
        nvmlDeviceGetMemoryInfo=lambda device: SimpleNamespace(
            used=1024**3, total=4 * 1024**3
        ),
        nvmlDeviceGetTemperature=lambda device, sensor: (_ for _ in ()).throw(
            RuntimeError("temperature unsupported")
        ),
        nvmlShutdown=lambda: None,
    )
    monkeypatch.setitem(sys.modules, "pynvml", fake_nvml)

    monitor = SystemMonitor()
    assert monitor._gpu_metrics() == (
        "Test NVIDIA GPU", 52.0, 1024.0, 4096.0, None
    )
    monitor.close()

