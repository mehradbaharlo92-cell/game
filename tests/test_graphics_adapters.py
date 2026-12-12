from framesense.hardware import _graphics_vendor, collect_graphics_adapters


def test_identifies_common_gpu_vendors():
    assert _graphics_vendor("PCI\\VEN_1002&DEV_1234") == "AMD"
    assert _graphics_vendor("PCI\\VEN_8086&DEV_1234") == "Intel"
    assert _graphics_vendor("PCI\\VEN_10DE&DEV_1234") == "NVIDIA"
    assert _graphics_vendor("PCI\\VEN_FFFF&DEV_1234") == "Unknown"


def test_graphics_adapters_are_empty_off_windows(monkeypatch):
    monkeypatch.setattr("framesense.hardware.os.name", "posix")
    assert collect_graphics_adapters() == []
