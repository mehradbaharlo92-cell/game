from pathlib import Path
from types import SimpleNamespace
import ctypes

import psutil

from framesense import presentmon


def test_process_lookup_finds_executable_inside_game_folder(tmp_path):
    install = tmp_path / "Game"
    install.mkdir()
    executable = install / "bin" / "game.exe"
    executable.parent.mkdir()
    executable.touch()
    process = SimpleNamespace(info={"pid": 4321, "exe": str(executable)})

    assert presentmon.find_running_game_process(
        str(install), lambda attrs: [process]
    ) == (4321, "game.exe")


def test_process_lookup_ignores_access_denied_and_unrelated_processes(tmp_path):
    install = tmp_path / "Game"
    install.mkdir()
    other = tmp_path / "other.exe"
    other.touch()

    class Inaccessible:
        @property
        def info(self):
            raise psutil.AccessDenied(pid=55)

    processes = [
        Inaccessible(),
        SimpleNamespace(info={"pid": 7, "exe": str(other)}),
        SimpleNamespace(info={"pid": 8, "exe": None}),
    ]
    assert presentmon.find_running_game_process(
        str(install), lambda attrs: processes
    ) is None


def test_provider_reports_windows_requirement_on_other_platforms(tmp_path, monkeypatch):
    monkeypatch.setattr(presentmon.sys, "platform", "linux")
    provider = presentmon.PresentMonProvider(tmp_path / "missing.dll")
    assert not provider.available
    assert "Windows only" in provider.status


def test_provider_reports_missing_optional_service(tmp_path, monkeypatch):
    monkeypatch.setattr(presentmon.sys, "platform", "win32")
    provider = presentmon.PresentMonProvider(tmp_path / "missing.dll")
    assert not provider.available
    assert "not installed" in provider.status


def test_provider_opens_and_closes_existing_service(tmp_path, monkeypatch):
    monkeypatch.setattr(presentmon.os, "name", "nt")
    dll_path = tmp_path / "PresentMonAPI2.dll"
    dll_path.touch()
    calls = []

    class FakeFunction:
        def __init__(self, callback):
            self.callback = callback

        def __call__(self, *args):
            return self.callback(*args)

    class FakeDLL:
        pass

    dll = FakeDLL()
    dll.pmOpenSession = FakeFunction(
        lambda output: setattr(
            ctypes.cast(output, ctypes.POINTER(ctypes.c_void_p)).contents,
            "value", 123
        ) or 0
    )
    dll.pmCloseSession = FakeFunction(lambda session: calls.append("close") or 0)
    dll.pmStartTrackingProcess = FakeFunction(lambda session, pid: 0)
    dll.pmStopTrackingProcess = FakeFunction(lambda session, pid: 0)
    dll.pmRegisterDynamicQuery = FakeFunction(lambda *args: 1)
    dll.pmFreeDynamicQuery = FakeFunction(lambda query: 0)
    dll.pmPollDynamicQuery = FakeFunction(lambda *args: 0)
    dll.pmGetIntrospectionRoot = FakeFunction(lambda *args: 1)
    dll.pmFreeIntrospectionRoot = FakeFunction(lambda *args: 0)

    provider = presentmon.PresentMonProvider(
        dll_path, dll_loader=lambda path: dll
    )
    assert provider.available
    provider.close()
    assert calls == ["close"]
    assert not provider.available
