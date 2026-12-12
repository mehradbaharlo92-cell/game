import json
from pathlib import Path

from framesense.games import discover_epic_games


def test_discovers_installed_epic_game(tmp_path: Path):
    install = tmp_path / "EpicTitle"
    install.mkdir()
    manifests = tmp_path / "Manifests"
    manifests.mkdir()
    (manifests / "sample.item").write_text(
        json.dumps({
            "DisplayName": "Sample Epic Title",
            "InstallLocation": str(install),
            "bIsIncomplete": False,
        }),
        encoding="utf-8",
    )

    games = discover_epic_games([manifests])

    assert len(games) == 1
    assert games[0].name == "Sample Epic Title"
    assert Path(games[0].install_dir) == install.resolve()
    assert games[0].source == "Epic Games"


def test_ignores_incomplete_and_missing_epic_games(tmp_path: Path):
    manifests = tmp_path / "Manifests"
    manifests.mkdir()
    (manifests / "incomplete.item").write_text(
        json.dumps({
            "DisplayName": "Incomplete",
            "InstallLocation": str(tmp_path / "missing"),
            "bIsIncomplete": True,
        }),
        encoding="utf-8",
    )
    (manifests / "missing.item").write_text(
        json.dumps({
            "DisplayName": "Missing",
            "InstallLocation": str(tmp_path / "missing"),
            "bIsIncomplete": False,
        }),
        encoding="utf-8",
    )

    assert discover_epic_games([manifests]) == []
