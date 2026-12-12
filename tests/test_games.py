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
