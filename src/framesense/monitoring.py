"""Read-only system telemetry for the Gaming Performance Optimizer."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional

import psutil


@dataclass(slots=True)
class SystemSnapshot:
    timestamp: str
    cpu_percent: float
    memory_percent: float
    memory_used_gb: float
    memory_total_gb: float
    cpu_temperature_c: Optional[float]
    gpu_name: Optional[str]
    gpu_percent: Optional[float]
    gpu_memory_used_mb: Optional[float]
    gpu_memory_total_mb: Optional[float]
    gpu_temperature_c: Optional[float]
    gpu_error: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


class SystemMonitor:
    """Collect a small, safe set of read-only performance metrics."""

    def __init__(self) -> None:
        self._nvml = None
        self._gpu_handle = None
        self._gpu_name: Optional[str] = None
        self._gpu_error: Optional[str] = None
        self._initialize_nvidia()

    def _initialize_nvidia(self) -> None:
        nvml = None
        initialized = False
        try:
            import pynvml as nvml_module

            nvml = nvml_module
            nvml.nvmlInit()
            initialized = True
            handle = nvml.nvmlDeviceGetHandleByIndex(0)
            raw_name = nvml.nvmlDeviceGetName(handle)
            self._nvml = nvml
            self._gpu_handle = handle
            self._gpu_name = (
                raw_name.decode("utf-8", errors="replace")
                if isinstance(raw_name, bytes) else str(raw_name)
            )
            self._gpu_error = None
        except Exception as exc:  # Optional driver/library: app remains usable.
            if initialized and nvml is not None:
                try:
                    nvml.nvmlShutdown()
                except Exception:
                    pass
            self._gpu_error = str(exc)[:180]
            self._nvml = None
            self._gpu_handle = None

    def close(self) -> None:
        """Release optional GPU telemetry resources."""
        if self._nvml is not None:
            try:
                self._nvml.nvmlShutdown()
            except Exception:
                pass
            finally:
                self._nvml = None
                self._gpu_handle = None

    @staticmethod
    def _cpu_temperature() -> Optional[float]:
        try:
            sensors = psutil.sensors_temperatures()
            for entries in sensors.values():
                for entry in entries:
                    if entry.current is not None and entry.current > 0:
                        label = (entry.label or "").lower()
                        if any(word in label for word in ("cpu", "package", "tctl", "tdie")):
                            return round(float(entry.current), 1)
            for entries in sensors.values():
                for entry in entries:
                    if entry.current is not None and entry.current > 0:
                        return round(float(entry.current), 1)
        except (AttributeError, OSError):
            pass
        return None

    def _gpu_metrics(self) -> tuple:
        if not self._nvml or self._gpu_handle is None:
            return self._gpu_name, None, None, None, self._gpu_error

        try:
            util = self._nvml.nvmlDeviceGetUtilizationRates(self._gpu_handle)
            memory = self._nvml.nvmlDeviceGetMemoryInfo(self._gpu_handle)
            try:
                temperature = self._nvml.nvmlDeviceGetTemperature(
                    self._gpu_handle, self._nvml.NVML_TEMPERATURE_GPU
                )
            except Exception:
                temperature = None
            return (
                self._gpu_name,
                float(util.gpu),
                round(memory.used / (1024 * 1024), 1),
                round(memory.total / (1024 * 1024), 1),
                None if temperature is None else float(temperature),
            )
        except Exception as exc:
            return self._gpu_name, None, None, None, str(exc)[:180]

    def snapshot(self) -> SystemSnapshot:
        memory = psutil.virtual_memory()
        gpu_name, gpu_percent, gpu_used, gpu_total, gpu_temperature_or_error = self._gpu_metrics()

        gpu_temperature = None
        gpu_error = self._gpu_error
        if isinstance(gpu_temperature_or_error, str):
            gpu_error = gpu_temperature_or_error
        elif gpu_temperature_or_error is not None:
            gpu_temperature = gpu_temperature_or_error

        return SystemSnapshot(
            timestamp=datetime.now(timezone.utc).isoformat(),
            cpu_percent=round(psutil.cpu_percent(interval=None), 1),
            memory_percent=round(memory.percent, 1),
            memory_used_gb=round((memory.total - memory.available) / (1024 ** 3), 2),
            memory_total_gb=round(memory.total / (1024 ** 3), 2),
            cpu_temperature_c=self._cpu_temperature(),
            gpu_name=gpu_name,
            gpu_percent=None if gpu_percent is None else round(gpu_percent, 1),
            gpu_memory_used_mb=gpu_used,
            gpu_memory_total_mb=gpu_total,
            gpu_temperature_c=gpu_temperature,
            gpu_error=gpu_error,
        )
