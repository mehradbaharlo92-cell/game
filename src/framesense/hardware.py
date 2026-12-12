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
