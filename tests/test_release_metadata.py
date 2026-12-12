"""Release metadata consistency checks."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_project_version_has_one_python_source_of_truth():
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version_module = (ROOT / "src/framesense/_version.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"$', version_module, re.MULTILINE)

    assert metadata["project"]["dynamic"] == ["version"]
    assert metadata["tool"]["setuptools"]["dynamic"]["version"]["attr"] == "framesense._version.__version__"
    assert match is not None
    assert match.group(1) == "0.5.0"


def test_installer_fallback_version_matches_project_version():
    version_module = (ROOT / "src/framesense/_version.py").read_text(encoding="utf-8")
    installer = (ROOT / "packaging/FrameSense.iss").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"$', version_module, re.MULTILINE)
    installer_match = re.search(r'#define AppVersion "([^"]+)"', installer)

    assert match is not None
    assert installer_match is not None
    assert installer_match.group(1) == match.group(1)
