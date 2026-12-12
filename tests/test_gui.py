from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def test_app_starts_and_waits_for_files():
    at = st_testing.AppTest.from_file(str(APP)).run(timeout=30)
    assert not at.exception
    assert "Waiting for both files" in at.info[0].value


def _pins(path):
    return {l.strip() for l in path.read_text().splitlines() if l.strip() and not l.startswith("#")}


def test_hosting_requirements_match_pins():
    root = APP.parents[1]
    expected = {p for p in _pins(root / "requirements.txt") if not p.startswith("pytest")} | _pins(root / "requirements-gui.txt")
    assert _pins(root / "app" / "requirements.txt") == expected
