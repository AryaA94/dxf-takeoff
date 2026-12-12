import sys
from pathlib import Path

import pytest

from takeoff.cli import main
from takeoff.core import Result, Row
from takeoff.diff import Change, diff_results, format_diff
from takeoff.mapping import parse_mapping
from takeoff.zones import filter_zone, parse_polygon, parse_rect, point_in_polygon, reference_point

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "samples"))
from make_samples import site, site_rev_b  # noqa: E402

L_SHAPE = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]  # concave


@pytest.mark.parametrize("p,inside", [
    ((2, 2), True), ((8, 2), True), ((2, 8), True),
    ((8, 8), False),  # in the notch of the L
    ((10, 2), True),  # on an edge counts as inside
    ((11, 2), False), ((-0.1, 5), False),
])
def test_point_in_concave_polygon(p, inside):
    assert point_in_polygon(p, L_SHAPE) is inside


def test_parse_rect_any_corner_order():
    assert parse_rect("10,5,0,0") == [(0, 0), (10, 0), (10, 5), (0, 5)]


@pytest.mark.parametrize("bad", ["1,2,3", "a,b,c,d"])
def test_parse_rect_rejects(bad):
    with pytest.raises(ValueError):
        parse_rect(bad)


def test_parse_polygon_needs_three_points():
    with pytest.raises(ValueError):
        parse_polygon("0,0;1,1")


def _row(item, geom, q=1.0):
    return Row(item, "1", "L", "LINE", q, "m", geom[0][0], geom[0][1], geom)


def test_reference_point_is_bbox_centre():
    assert reference_point(_row("a", [(0, 0), (10, 0), (10, 4)])) == (5, 2)


def test_filter_zone_keeps_whole_entities():
    res = Result([_row("Curb", [(0, 0), (10, 0)], 10), _row("Curb", [(20, 0), (30, 0)], 10)],
                 {}, {}, {}, [], "metres", 1.0)
    out = filter_zone(res, parse_rect("-1,-1,12,1"))
    assert out.totals() == {"Curb": 10}  # second line is outside; first is not clipped
    assert "kept 1 of 2" in out.warnings[-1]


def test_diff_results_and_percent():
    m = parse_mapping({"items": [{"name": "A", "layer": "A", "measure": "length", "unit": "m"},
                                 {"name": "B", "layer": "B", "measure": "length", "unit": "m"}]})
    old = Result([_row("A", [(0, 0), (1, 0)], 10)], {}, {}, {}, [], "metres", 1.0)
    new = Result([_row("A", [(0, 0), (1, 0)], 12), _row("B", [(0, 0), (1, 0)], 3)], {}, {}, {}, [], "metres", 1.0)
    a, b = diff_results(old, new, m)
    assert (a.delta, a.percent) == (pytest.approx(2), pytest.approx(20))
    assert b.percent is None and b.delta == 3
    text = format_diff([a, b])
    assert "+20.0%" in text and "new" in text


def test_tiny_float_noise_is_not_a_change():
    m = parse_mapping({"items": [{"name": "A", "layer": "A", "measure": "length", "unit": "m"}]})
    old = Result([_row("A", [(0, 0)], 1.0)], {}, {}, {}, [], "metres", 1.0)
    new = Result([_row("A", [(0, 0)], 1.0 + 1e-12)], {}, {}, {}, [], "metres", 1.0)
    assert diff_results(old, new, m)[0].delta == 0


def test_diff_cli(tmp_path, capsys):
    a, b = tmp_path / "a.dxf", tmp_path / "b.dxf"
    site(a)
    site_rev_b(b)
    assert main(["diff", str(a), str(b), "--map", str(ROOT / "samples/site_map.yaml"), "--only-changed"]) == 0
    out = capsys.readouterr().out
    assert "3 of 5 items changed" in out
    assert "+48.000" in out and "-100.0%" in out and "Lawn" not in out


def test_run_cli_with_zone(tmp_path, capsys):
    a = tmp_path / "a.dxf"
    site(a)
    assert main(["run", str(a), "--map", str(ROOT / "samples/site_map.yaml"), "--zone-rect=-1,-5,45,13"]) == 0
    assert "42.500 m" in capsys.readouterr().out
