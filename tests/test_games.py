from pathlib import Path

from framesense.games import discover_steam_games


def test_discovers_installed_games_from_steam_manifest(tmp_path: Path):
    steam = tmp_path / "Steam"
    steamapps = steam / "steamapps"
    common = steamapps / "common"
    game_dir = common / "Example Game"
    game_dir.mkdir(parents=True)
    (steamapps / "appmanifest_123.acf").write_text(
        '"AppState"\n{\n    "name" "Example Game"\n'
        '    "installdir" "Example Game"\n}\n',
        encoding="utf-8",
    )

    games = discover_steam_games([steam])

    assert len(games) == 1
    assert games[0].name == "Example Game"
    assert Path(games[0].install_dir) == game_dir.resolve()
    assert games[0].source == "Steam"


def test_ignores_manifest_when_install_directory_is_missing(tmp_path: Path):
    steamapps = tmp_path / "Steam" / "steamapps"
    steamapps.mkdir(parents=True)
    (steamapps / "appmanifest_456.acf").write_text(
        '"AppState"\n{\n    "name" "Missing Game"\n'
        '    "installdir" "Missing Game"\n}\n',
        encoding="utf-8",
    )

    assert discover_steam_games([steamapps.parent]) == []


def test_reads_additional_steam_library(tmp_path: Path):
    steam = tmp_path / "Steam"
    extra = tmp_path / "GamesLibrary"
    extra_common = extra / "steamapps" / "common"
    (extra_common / "Second Game").mkdir(parents=True)
    (steam / "steamapps").mkdir(parents=True)
    (steam / "steamapps" / "libraryfolders.vdf").write_text(
        '"libraryfolders"\n{\n "1" { "path" "' + str(extra).replace("\\", "\\\\") + '" }\n}\n',
        encoding="utf-8",
    )
    (extra / "steamapps" / "appmanifest_789.acf").write_text(
        '"AppState"\n{\n    "name" "Second Game"\n'
        '    "installdir" "Second Game"\n}\n',
        encoding="utf-8",
    )

    games = discover_steam_games([steam])

    assert [game.name for game in games] == ["Second Game"]


from framesense.games import discover_epic_games


def test_discovers_installed_epic_game_from_manifest(tmp_path: Path):
    manifests = tmp_path / "Manifests"
    install = tmp_path / "EpicTitle"
    manifests.mkdir()
    install.mkdir()
    (manifests / "example.item").write_text(
        __import__("json").dumps({
            "DisplayName": "Example Epic Game",
            "InstallLocation": str(install),
            "bIsIncomplete": False,
        }),
        encoding="utf-8",
    )

    games = discover_epic_games([manifests])

    assert len(games) == 1
    assert games[0].name == "Example Epic Game"
    assert Path(games[0].install_dir) == install.resolve()
    assert games[0].source == "Epic Games"


def test_ignores_incomplete_and_missing_epic_installations(tmp_path: Path):
    manifests = tmp_path / "Manifests"
    manifests.mkdir()
    (manifests / "incomplete.item").write_text(
        '{"DisplayName":"Incomplete","InstallLocation":"' + str(tmp_path) + '","bIsIncomplete":true}',
        encoding="utf-8",
    )
    (manifests / "missing.item").write_text(
        '{"DisplayName":"Missing","InstallLocation":"' + str(tmp_path / "missing") + '"}',
        encoding="utf-8",
    )

    assert discover_epic_games([manifests]) == []


def test_detects_running_game_by_executable_location(tmp_path, monkeypatch):
    import psutil
    from types import SimpleNamespace
    from framesense.games import GameEntry, detect_running_games

    install = tmp_path / "Sample Game"
    install.mkdir()
    executable = install / "bin" / "game.exe"
    executable.parent.mkdir()
    executable.touch()
    game = GameEntry("Sample Game", str(install), "Steam")
    monkeypatch.setattr(
        psutil,
        "process_iter",
        lambda attrs: [SimpleNamespace(info={"exe": str(executable)})],
    )

    assert detect_running_games([game]) == {str(install.resolve()).casefold()}


def test_running_game_detection_ignores_unrelated_and_inaccessible_processes(tmp_path):
    import psutil
    from types import SimpleNamespace
    from framesense.games import GameEntry, detect_running_games

    install = tmp_path / "Sample Game"
    install.mkdir()
    unrelated = tmp_path / "other.exe"
    unrelated.touch()
    game = GameEntry("Sample Game", str(install), "Steam")

    class Inaccessible:
        @property
        def info(self):
            raise psutil.AccessDenied(pid=123)

    processes = [
        SimpleNamespace(info={"exe": str(unrelated)}),
        Inaccessible(),
        SimpleNamespace(info={"exe": None}),
    ]

    assert detect_running_games([game], lambda attrs: processes) == set()



def test_ignores_valid_json_that_is_not_an_epic_manifest_object(tmp_path: Path):
    manifests = tmp_path / "Manifests"
    manifests.mkdir()
    (manifests / "array.item").write_text('["not", "a", "manifest"]', encoding="utf-8")
    (manifests / "scalar.item").write_text('"not a manifest"', encoding="utf-8")
    (manifests / "null.item").write_text("null", encoding="utf-8")

    assert discover_epic_games([manifests]) == []
