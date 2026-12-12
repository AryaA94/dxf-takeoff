from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def test_app_starts_and_waits_for_files():
    at = st_testing.AppTest.from_file(str(APP)).run(timeout=30)
    assert not at.exception
    assert "Waiting for both files" in at.info[0].value
