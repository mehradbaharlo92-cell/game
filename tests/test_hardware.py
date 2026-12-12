from types import SimpleNamespace

import psutil

from framesense.hardware import _graphics_vendor, collect_graphics_adapters, collect_hardware_info


def test_collects_read_only_hardware_inventory(monkeypatch):
    monkeypatch.setattr("framesense.hardware.platform.processor", lambda: "Test CPU")
    monkeypatch.setattr("framesense.hardware.platform.system", lambda: "TestOS")
    monkeypatch.setattr("framesense.hardware.platform.release", lambda: "1")
    monkeypatch.setattr("framesense.hardware.platform.machine", lambda: "x86_64")
    monkeypatch.setattr(psutil, "cpu_count", lambda logical=True: 8 if logical else 4)
    monkeypatch.setattr(
        psutil,
        "virtual_memory",
        lambda: SimpleNamespace(total=16 * 1024**3),
    )

    info = collect_hardware_info()

    assert info.processor == "Test CPU"
    assert info.physical_cores == 4
    assert info.logical_cores == 8
    assert info.operating_system == "TestOS 1"
    assert info.architecture == "x86_64"
    assert info.total_memory_gb == 16.0


def test_identifies_common_gpu_vendors():
    assert _graphics_vendor("PCI\\VEN_1002&DEV_1234") == "AMD"
    assert _graphics_vendor("PCI\\VEN_8086&DEV_1234") == "Intel"
    assert _graphics_vendor("PCI\\VEN_10DE&DEV_1234") == "NVIDIA"
    assert _graphics_vendor("PCI\\VEN_FFFF&DEV_1234") == "Unknown"


def test_graphics_adapters_are_empty_off_windows(monkeypatch):
    monkeypatch.setattr("framesense.hardware.os.name", "posix")
    assert collect_graphics_adapters() == []
