"""Read-only discovery of installed Steam games."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class GameEntry:
    name: str
    install_dir: str
    source: str = "Steam"


def _default_steam_roots() -> list[Path]:
    roots: list[Path] = []
    if os.name == "nt":
        for key in ("LOCALAPPDATA", "PROGRAMFILES(X86)", "PROGRAMFILES"):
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

    for match in re.finditer(r'"path"\\s*"([^"]+)"', text):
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
                name_match = re.search(r'"name"\\s*"([^"]+)"', data)
                dir_match = re.search(r'"installdir"\\s*"([^"]+)"', data)
                if not name_match or not dir_match:
                    continue
                install_dir = (manifests / "common" / dir_match.group(1)).resolve()
                common_dir = (manifests / "common").resolve()
                if not install_dir.is_relative_to(common_dir) or not install_dir.is_dir():
                    continue
                key = str(install_dir).casefold()
                found[key] = GameEntry(name_match.group(1), str(install_dir))

    return sorted(found.values(), key=lambda game: game.name.casefold())
