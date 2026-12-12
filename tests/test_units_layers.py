import ezdxf
import pytest

from takeoff.core import run_takeoff
from takeoff.mapping import parse_mapping
from takeoff.units import scale_to_metres

MAP = parse_mapping({"items": [
    {"name": "Curb", "layer": "CURB", "measure": "length", "unit": "m"},
    {"name": "Paving", "layer": "PAVE", "measure": "area", "unit": "m2"},
    {"name": "Lamp", "block": "LAMP", "measure": "count", "unit": "ea"},
]})


def make(insunits):
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = insunits
    doc.blocks.new("LAMP").add_circle((0, 0), 1)
    return doc


def test_millimetres_convert_lengths_and_areas():
    doc = make(4)
    msp = doc.modelspace()
    msp.add_line((0, 0), (2500, 0), dxfattribs={"layer": "CURB"})
    msp.add_lwpolyline([(0, 0), (2000, 0), (2000, 3000), (0, 3000)], close=True, dxfattribs={"layer": "PAVE"})
    res = run_takeoff(doc, MAP)
    assert res.totals()["Curb"] == pytest.approx(2.5)
    assert res.totals()["Paving"] == pytest.approx(6.0)  # area scales by factor squared
    assert res.warnings == []


def test_feet():
    doc = make(2)
    doc.modelspace().add_line((0, 0), (10, 0), dxfattribs={"layer": "CURB"})
    assert run_takeoff(doc, MAP).totals()["Curb"] == pytest.approx(3.048)


def test_unset_units_warns_and_assumes_metres():
    doc = make(0)
    doc.modelspace().add_line((0, 0), (10, 0), dxfattribs={"layer": "CURB"})
    res = run_takeoff(doc, MAP)
    assert res.totals()["Curb"] == pytest.approx(10.0)
    assert any("$INSUNITS is unset" in w for w in res.warnings)


def test_unset_units_with_assumed_mm():
    doc = make(0)
    f, name, warns = scale_to_metres(doc, assume="mm")
    assert f == 0.001 and name == "millimetres" and warns


def test_counts_do_not_scale():
    doc = make(4)
    doc.modelspace().add_blockref("LAMP", (5000, 0))
    assert run_takeoff(doc, MAP).totals()["Lamp"] == 1


def test_frozen_and_off_layers_skipped_by_default():
    doc = make(6)
    doc.layers.add("CURB").freeze()
    doc.layers.add("PAVE").off()
    msp = doc.modelspace()
    msp.add_line((0, 0), (10, 0), dxfattribs={"layer": "CURB"})
    msp.add_circle((0, 0), 1, dxfattribs={"layer": "PAVE"})
    res = run_takeoff(doc, MAP)
    assert res.rows == []
    assert res.skipped == {"CURB": 1, "PAVE": 1}
    res2 = run_takeoff(doc, MAP, include_hidden=True)
    assert set(res2.totals()) == {"Curb", "Paving"}


def test_unmapped_layers_are_reported():
    doc = make(6)
    msp = doc.modelspace()
    msp.add_line((0, 0), (10, 0), dxfattribs={"layer": "CURB"})
    msp.add_circle((0, 0), 1, dxfattribs={"layer": "TREES"})
    msp.add_text("note", dxfattribs={"layer": "NOTES"})
    res = run_takeoff(doc, MAP)
    assert res.unmapped == {("TREES", "CIRCLE"): 1, ("NOTES", "TEXT"): 1}
    assert any("unmapped" in w and "NOTES" in w and "TREES" in w for w in res.warnings)


def test_wrong_entity_type_on_mapped_layer_is_reported():
    doc = make(6)
    doc.modelspace().add_lwpolyline([(0, 0), (1, 0), (1, 1)], dxfattribs={"layer": "PAVE"})  # open
    res = run_takeoff(doc, MAP)
    assert res.not_measurable == {("Paving", "LWPOLYLINE"): 1}
    assert res.unmapped == {("PAVE", "LWPOLYLINE"): 1}


@pytest.mark.parametrize("bad", [
    {"name": "x", "layer": "A", "measure": "volume", "unit": "m3"},
    {"name": "x", "layer": "A", "measure": "length", "unit": "m2"},
    {"name": "x", "measure": "length", "unit": "m"},
    {"name": "x", "block": "B", "measure": "length", "unit": "m"},
    {"name": "x", "layer": "A", "measure": "length", "unit": "m", "waste": 5},
])
def test_bad_mapping_rejected(bad):
    with pytest.raises(ValueError):
        parse_mapping({"items": [bad]})
