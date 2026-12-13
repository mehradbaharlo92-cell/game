"""Optional live FPS and displayed-frame-time telemetry via PresentMon Service.

The provider only connects to an already-installed PresentMon Service. It never
installs services, requests elevation, or launches/controls the target game.
"""
from __future__ import annotations

import ctypes
import os
import sys
import struct
from pathlib import Path
from typing import Callable

import psutil


# Values are defined by the PresentMon API 2 public header.
_PM_METRIC_DISPLAYED_FPS = 11
_PM_METRIC_DISPLAYED_FRAME_TIME = 85
_PM_STAT_AVG = 1
_PM_STATUS_SUCCESS = 0


class _QueryElement(ctypes.Structure):
    _fields_ = [
        ("metric", ctypes.c_int),
        ("stat", ctypes.c_int),
        ("device_id", ctypes.c_uint32),
        ("array_index", ctypes.c_uint32),
        ("data_offset", ctypes.c_uint64),
        ("data_size", ctypes.c_uint64),
    ]


def find_running_game_process(install_dir: str, process_iter=None) -> tuple[int, str] | None:
    """Return the PID and executable name for a process inside a game folder."""
    root = Path(install_dir).resolve()
    iterator = process_iter or psutil.process_iter
    try:
        for process in iterator(["pid", "exe"]):
            try:
                info = process.info or {}
                executable = info.get("exe")
                pid = info.get("pid")
                if not executable or not isinstance(pid, int):
                    continue
                path = Path(executable).resolve()
                if path.is_relative_to(root):
                    return pid, path.name
            except (psutil.Error, OSError, ValueError, TypeError):
                continue
    except (psutil.Error, OSError, TypeError):
        return None
    return None


class PresentMonProvider:
    """Small ctypes client for the optional PresentMon 2.3.1+ service API."""

    def __init__(
        self,
        dll_path: str | Path | None = None,
        dll_loader: Callable | None = None,
    ) -> None:
        self._dll = None
        self._session = ctypes.c_void_p()
        self._query = ctypes.c_void_p()
        self._target_pid: int | None = None
        self._blob = None
        self._elements = None
        self.status = "PresentMon Service is not available."
        self._dll_path = Path(dll_path) if dll_path else self.default_dll_path()

        if sys.platform != "win32":
            self.status = "FPS capture is supported on Windows only."
            return
        if not self._dll_path.is_file():
            self.status = "Optional PresentMon Service not installed."
            return

        try:
            loader = dll_loader or ctypes.WinDLL
            self._dll = loader(str(self._dll_path))
            self._bind_functions()
            result = self._dll.pmOpenSession(ctypes.byref(self._session))
            if result != _PM_STATUS_SUCCESS or not self._session.value:
                self._dll = None
                self.status = f"PresentMon service connection failed (status {result})."
                return
            self.status = "PresentMon ready — select a running game to track FPS."
        except (OSError, AttributeError, TypeError, ValueError) as exc:
            self._dll = None
            self.status = f"PresentMon unavailable: {str(exc)[:100]}"

    @staticmethod
    def default_dll_path() -> Path:
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        return Path(program_files) / "Intel" / "PresentMon" / "PresentMonAPI2.dll"

    @property
    def available(self) -> bool:
        return self._dll is not None and bool(self._session.value)

    @property
    def is_tracking(self) -> bool:
        return self._target_pid is not None and bool(self._query.value)

    def _bind_functions(self) -> None:
        dll = self._dll
        dll.pmOpenSession.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        dll.pmOpenSession.restype = ctypes.c_int
        dll.pmCloseSession.argtypes = [ctypes.c_void_p]
        dll.pmCloseSession.restype = ctypes.c_int
        dll.pmStartTrackingProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        dll.pmStartTrackingProcess.restype = ctypes.c_int
        dll.pmStopTrackingProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        dll.pmStopTrackingProcess.restype = ctypes.c_int
        dll.pmRegisterDynamicQuery.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(_QueryElement), ctypes.c_uint64,
            ctypes.c_double, ctypes.c_double,
        ]
        dll.pmRegisterDynamicQuery.restype = ctypes.c_int
        dll.pmFreeDynamicQuery.argtypes = [ctypes.c_void_p]
        dll.pmFreeDynamicQuery.restype = ctypes.c_int
        dll.pmPollDynamicQuery.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_uint32),
        ]
        dll.pmPollDynamicQuery.restype = ctypes.c_int

    def start_tracking(self, process_id: int) -> bool:
        if not self.available or process_id <= 0:
            return False
        self.stop_tracking()
        result = self._dll.pmStartTrackingProcess(self._session, process_id)
        if result != _PM_STATUS_SUCCESS:
            self.status = f"PresentMon could not track this process (status {result})."
            return False

        elements = (_QueryElement * 2)()
        elements[0].metric = _PM_METRIC_DISPLAYED_FPS
        elements[0].stat = _PM_STAT_AVG
        elements[1].metric = _PM_METRIC_DISPLAYED_FRAME_TIME
        elements[1].stat = _PM_STAT_AVG
        query = ctypes.c_void_p()
        result = self._dll.pmRegisterDynamicQuery(
            self._session, ctypes.byref(query), elements, 2, 1000.0, 1064.0
        )
        if result != _PM_STATUS_SUCCESS or not query.value:
            self._dll.pmStopTrackingProcess(self._session, process_id)
            self.status = f"PresentMon query setup failed (status {result})."
            return False

        blob_size = max(
            int(item.data_offset + item.data_size) for item in elements
        )
        if blob_size <= 0 or any(item.data_size < ctypes.sizeof(ctypes.c_double) for item in elements):
            self._dll.pmFreeDynamicQuery(query)
            self._dll.pmStopTrackingProcess(self._session, process_id)
            self.status = "PresentMon returned an unsupported metric layout."
            return False

        self._query = query
        self._elements = elements
        self._blob = (ctypes.c_uint8 * blob_size)()
        self._target_pid = process_id
        self.status = f"Tracking process {process_id}; waiting for frame samples…"
        return True

    def poll(self) -> tuple[float, float] | None:
        if not self.is_tracking:
            return None
        swap_chains = ctypes.c_uint32(0)
        result = self._dll.pmPollDynamicQuery(
            self._query, self._target_pid, self._blob, ctypes.byref(swap_chains)
        )
        if result != _PM_STATUS_SUCCESS:
            self.status = f"PresentMon polling failed (status {result})."
            self.stop_tracking()
            return None
        if swap_chains.value == 0:
            return None

        fps_element, frame_time_element = self._elements
        fps = ctypes.c_double.from_buffer(
            self._blob, int(fps_element.data_offset)
        ).value
        frame_time = ctypes.c_double.from_buffer(
            self._blob, int(frame_time_element.data_offset)
        ).value
        if not (0 < fps < 10000 and 0 < frame_time < 10000):
            return None
        self.status = f"Tracking process {self._target_pid}"
        return round(fps, 1), round(frame_time, 2)

    def stop_tracking(self) -> None:
        if self._query.value and self._dll is not None:
            self._dll.pmFreeDynamicQuery(self._query)
            self._query = ctypes.c_void_p()
        if self._target_pid is not None and self._dll is not None:
            self._dll.pmStopTrackingProcess(self._session, self._target_pid)
        self._target_pid = None
        self._elements = None
        self._blob = None

    def close(self) -> None:
        self.stop_tracking()
        if self._session.value and self._dll is not None:
            self._dll.pmCloseSession(self._session)
        self._session = ctypes.c_void_p()
        self._dll = None
