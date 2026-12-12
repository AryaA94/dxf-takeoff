import shutil
import subprocess

import ezdxf
import pytest
from openpyxl import load_workbook

from takeoff.core import run_takeoff
from takeoff.excel import write_workbook
from takeoff.mapping import parse_mapping

MAP = parse_mapping({
    "rate_note": "EXAMPLE ONLY, not real prices",
    "items": [
        {"name": "Curb", "layer": "CURB", "measure": "length", "unit": "m", "waste": 0.05, "rate": 10},
        {"name": "Lamp", "block": "LAMP", "measure": "count", "unit": "ea"},
    ],
})


@pytest.fixture
def workbook(tmp_path):
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 6
    doc.blocks.new("LAMP").add_circle((0, 0), 1)
    msp = doc.modelspace()
    msp.add_line((0, 0), (30, 0), dxfattribs={"layer": "CURB"})
    msp.add_line((0, 5), (12.5, 5), dxfattribs={"layer": "CURB"})
    for x in range(3):
        msp.add_blockref("LAMP", (x, 9))
    msp.add_circle((0, 0), 2, dxfattribs={"layer": "TREES"})
    return write_workbook(run_takeoff(doc, MAP), MAP, tmp_path / "r.xlsx", drawing="test")


def test_sheets_and_formulas(workbook):
    wb = load_workbook(workbook)
    assert wb.sheetnames == ["Summary", "Detail", "Unmapped", "Info"]
    s = wb["Summary"]
    assert s["D2"].value.startswith("=SUMIF(Detail!")
    assert s["F2"].value == "=D2*(1+E2)"
    assert "EXAMPLE ONLY" in s["G1"].value
    assert s["I2"].value == pytest.approx(42.5)  # value written by the tool
    assert s["I3"].value == 3
    assert wb["Detail"].max_row == 1 + 2 + 3
    assert wb["Unmapped"]["A2"].value == "TREES"


@pytest.mark.skipif(not (shutil.which("soffice") or shutil.which("libreoffice")), reason="LibreOffice not installed")
def test_formulas_recalculate_in_libreoffice(workbook, tmp_path):
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    out = tmp_path / "recalc"
    subprocess.run([exe, "--headless", "--convert-to", "xlsx", "--outdir", str(out), str(workbook)],
                   check=True, capture_output=True, timeout=180)
    s = load_workbook(out / "r.xlsx", data_only=True)["Summary"]
    assert s["D2"].value == pytest.approx(s["I2"].value)  # SUMIF result == tool's own sum
    assert s["D3"].value == pytest.approx(s["I3"].value)
    assert s["F2"].value == pytest.approx(42.5 * 1.05)
    assert s["H2"].value == pytest.approx(42.5 * 1.05 * 10)
