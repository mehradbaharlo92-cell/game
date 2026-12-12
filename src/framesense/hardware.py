"""Read-only hardware and operating-system inventory."""
from __future__ import annotations

import os
import platform
from dataclasses import asdict, dataclass

import psutil


@dataclass(frozen=True, slots=True)
class HardwareInfo:
    processor: str
    physical_cores: int | None
    logical_cores: int
    operating_system: str
    architecture: str
    total_memory_gb: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class GraphicsAdapter:
    name: str
    vendor: str
    device_id: str


def _graphics_vendor(hardware_id: str) -> str:
    value = hardware_id.upper()
    if "VEN_1002" in value:
        return "AMD"
    if "VEN_8086" in value:
        return "Intel"
    if "VEN_10DE" in value:
        return "NVIDIA"
    return "Unknown"


def collect_graphics_adapters() -> list[GraphicsAdapter]:
    """Read installed display-adapter names from Windows device-class registry."""
    if os.name != "nt":
        return []

    import winreg

    class_path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    adapters: dict[str, GraphicsAdapter] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, class_path) as root:
            index = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1
                if not subkey_name.isdigit():
                    continue
                try:
                    with winreg.OpenKey(root, subkey_name) as device:
                        name = str(winreg.QueryValueEx(device, "DriverDesc")[0]).strip()
                        hardware_id = str(winreg.QueryValueEx(device, "MatchingDeviceId")[0]).strip()
                except OSError:
                    continue
                if not name or not hardware_id:
                    continue
                key = hardware_id.casefold()
                adapters[key] = GraphicsAdapter(
                    name=name,
                    vendor=_graphics_vendor(hardware_id),
                    device_id=hardware_id,
                )
    except OSError:
        return []

    return sorted(adapters.values(), key=lambda adapter: (adapter.vendor, adapter.name.casefold()))


def collect_hardware_info() -> HardwareInfo:
    """Collect stable host inventory without probing or changing device settings."""
    processor = (
        platform.processor()
        or os.environ.get("PROCESSOR_IDENTIFIER", "").strip()
        or platform.machine()
        or "Unknown processor"
    )
    physical = psutil.cpu_count(logical=False)
    logical = psutil.cpu_count(logical=True) or os.cpu_count() or 0
    memory = psutil.virtual_memory()
    return HardwareInfo(
        processor=processor,
        physical_cores=physical,
        logical_cores=logical,
        operating_system=f"{platform.system()} {platform.release()}",
        architecture=platform.machine() or "Unknown",
        total_memory_gb=round(memory.total / (1024 ** 3), 2),
    )
