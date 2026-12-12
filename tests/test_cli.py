import sys
from pathlib import Path

from openpyxl import load_workbook

from takeoff.cli import main

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "samples"))
from make_samples import site, track  # noqa: E402


def test_run_writes_report_and_markup(tmp_path, capsys):
    dxf = tmp_path / "site.dxf"
    site(dxf)
    out, pdf, png = tmp_path / "r.xlsx", tmp_path / "m.pdf", tmp_path / "m.png"
    assert main(["run", str(dxf), "--map", str(ROOT / "samples/site_map.yaml"), "--out", str(out), "--markup", str(pdf)]) == 0
    assert main(["run", str(dxf), "--map", str(ROOT / "samples/site_map.yaml"), "--markup", str(png)]) == 0
    text = capsys.readouterr()
    assert "Building pad" in text.out and "240.000 m2" in text.out
    assert "unmapped" in text.err and "frozen" in text.err
    assert pdf.read_bytes()[:4] == b"%PDF"
    assert png.read_bytes()[:4] == b"\x89PNG"
    assert load_workbook(out).sheetnames[0] == "Summary"


def test_chainage_command(tmp_path, capsys):
    dxf = tmp_path / "track.dxf"
    track(dxf)
    rc = main(["chainage", str(dxf), "--map", str(ROOT / "samples/track_map.yaml"), "--from", "10+000", "--to", "10+500"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "10+000.000 to 11+000.000" in out
    assert "Sleeper from 10+000.000 to 10+500.000: 834 ea" in out


def test_bad_mapping_exits_with_error(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text("items:\n  - {name: x, layer: A, measure: length, unit: m2}\n")
    dxf = tmp_path / "site.dxf"
    site(dxf)
    assert main(["run", str(dxf), "--map", str(bad)]) == 2
    assert "error:" in capsys.readouterr().err
