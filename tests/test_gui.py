from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def test_app_runs_default_sample():
    at = st_testing.AppTest.from_file(str(APP)).run(timeout=60)
    assert not at.exception and not at.error
    rows = {r["Item"]: r["Quantity"] for r in at.table[0].value.to_dict("records")}
    assert rows["Luminaire"] == 14 and rows["Receptacle"] == 12  # hand-checked sample values


def test_app_switches_sample_and_upload_mode():
    at = st_testing.AppTest.from_file(str(APP)).run(timeout=60)
    at.selectbox[0].select("Site plan (mm)").run(timeout=60)
    rows = {r["Item"]: r["Quantity"] for r in at.table[0].value.to_dict("records")}
    assert rows["Building pad"] == 240.0
    at.radio[0].set_value("Upload my own files").run(timeout=60)
    assert "Waiting for both files" in at.info[0].value


def _pins(path):
    return {l.strip() for l in path.read_text().splitlines() if l.strip() and not l.startswith("#")}


def test_hosting_requirements_match_pins():
    root = APP.parents[1]
    expected = {p for p in _pins(root / "requirements.txt") if not p.startswith("pytest")} | _pins(root / "requirements-gui.txt")
    assert _pins(root / "app" / "requirements.txt") == expected
