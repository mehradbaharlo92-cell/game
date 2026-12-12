"""Read-only discovery for supported desktop game libraries."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import psutil


@dataclass(frozen=True, slots=True)
class GameEntry:
    name: str
    install_dir: str
    source: str = "Steam"


def _default_steam_roots() -> list[Path]:
    roots: list[Path] = []
    if os.name == "nt":
        for key in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
            value = os.environ.get(key)
            if value:
                roots.append(Path(value) / "Steam")
    else:
        home = Path.home()
        roots.extend((home / ".steam" / "steam", home / ".local" / "share" / "Steam"))
    return roots


def _library_paths(steam_root: Path) -> list[Path]:
    libraries = [steam_root]
    config = steam_root / "steamapps" / "libraryfolders.vdf"
    try:
        text = config.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return libraries

    for match in re.finditer(r'"path"\s*"([^"]+)"', text):
        raw = match.group(1).replace("\\\\", "\\")
        path = Path(raw)
        if path not in libraries:
            libraries.append(path)
    return libraries


def discover_steam_games(steam_roots: Iterable[Path] | None = None) -> list[GameEntry]:
    """Find installed Steam titles from manifests; never scans arbitrary folders."""
    roots = list(steam_roots) if steam_roots is not None else _default_steam_roots()
    found: dict[str, GameEntry] = {}

    for root in roots:
        for library in _library_paths(root):
            manifests = library / "steamapps"
            try:
                files = sorted(manifests.glob("appmanifest_*.acf"))
            except OSError:
                continue
            for manifest in files:
                try:
                    data = manifest.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                name_match = re.search(r'"name"\s*"([^"]+)"', data)
                dir_match = re.search(r'"installdir"\s*"([^"]+)"', data)
                if not name_match or not dir_match:
                    continue
                install_dir = (manifests / "common" / dir_match.group(1)).resolve()
                common_dir = (manifests / "common").resolve()
                if not install_dir.is_relative_to(common_dir) or not install_dir.is_dir():
                    continue
                key = str(install_dir).casefold()
                found[key] = GameEntry(name_match.group(1), str(install_dir), "Steam")

    return sorted(found.values(), key=lambda game: game.name.casefold())


def _default_epic_manifest_dirs() -> list[Path]:
    if os.name != "nt":
        return []
    program_data = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    local_app_data = os.environ.get("LOCALAPPDATA")
    paths = [Path(program_data) / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"]
    if local_app_data:
        paths.append(Path(local_app_data) / "EpicGamesLauncher" / "Saved" / "Data" / "Manifests")
    return paths


def discover_epic_games(manifest_dirs: Iterable[Path] | None = None) -> list[GameEntry]:
    """Find installed Epic titles from launcher manifests without modifying them."""
    directories = list(manifest_dirs) if manifest_dirs is not None else _default_epic_manifest_dirs()
    found: dict[str, GameEntry] = {}
    for directory in directories:
        try:
            manifests = sorted(directory.glob("*.item"))
        except OSError:
            continue
        for manifest in manifests:
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                continue
            # A valid JSON document is not necessarily a launcher manifest object.
            if not isinstance(data, dict):
                continue
            if data.get("bIsIncomplete", False):
                continue
            name = data.get("DisplayName")
            location = data.get("InstallLocation")
            if not isinstance(name, str) or not name.strip():
                continue
            if not isinstance(location, str) or not location.strip():
                continue
            install_dir = Path(location).expanduser().resolve()
            if not install_dir.is_dir():
                continue
            key = str(install_dir).casefold()
            found[key] = GameEntry(name.strip(), str(install_dir), "Epic Games")
    return sorted(found.values(), key=lambda game: game.name.casefold())


def discover_installed_games() -> list[GameEntry]:
    """Combine supported launcher providers and de-duplicate by install path."""
    found: dict[str, GameEntry] = {}
    for game in (*discover_steam_games(), *discover_epic_games()):
        found[game.install_dir.casefold()] = game
    return sorted(found.values(), key=lambda game: game.name.casefold())


def detect_running_games(games: Iterable[GameEntry], process_iter=None) -> set[str]:
    """Return install paths containing a currently running game executable.

    Process inspection is read-only. Access-denied and short-lived processes are
    ignored so detection remains safe on systems with restricted permissions.
    """
    iterator = process_iter or psutil.process_iter
    running: set[str] = set()
    game_paths = {
        str(Path(game.install_dir).resolve()).casefold(): Path(game.install_dir).resolve()
        for game in games
    }
    if not game_paths:
        return running

    try:
        processes = iterator(["exe"])
        for process in processes:
            try:
                executable = (process.info or {}).get("exe")
                if not executable:
                    continue
                executable_path = Path(executable).resolve()
                for install_path, install_root in game_paths.items():
                    try:
                        if executable_path.is_relative_to(install_root):
                            running.add(install_path)
                            break
                    except (OSError, ValueError):
                        continue
            except (psutil.Error, OSError, ValueError, TypeError):
                continue
    except (psutil.Error, OSError, TypeError):
        return running
    return running
