import math
from collections import Counter

import ezdxf
import pytest

from takeoff.measure import entity_area, expand_insert


@pytest.fixture
def doc():
    return ezdxf.new()


def segment_area(chord, bulge):
    """Exact area between a chord and its arc: r^2 / 2 * (theta - sin theta)."""
    theta = 4 * math.atan(abs(bulge))
    r = chord / (2 * math.sin(theta / 2))
    return r * r / 2 * (theta - math.sin(theta))


def test_rectangle(doc):
    pl = doc.modelspace().add_lwpolyline([(0, 0), (20, 0), (20, 12), (0, 12)], close=True)
    assert entity_area(pl) == pytest.approx(240.0)


def test_clockwise_gives_positive_area(doc):
    pl = doc.modelspace().add_lwpolyline([(0, 0), (0, 12), (20, 12), (20, 0)], close=True)
    assert entity_area(pl) == pytest.approx(240.0)


def test_circle(doc):
    c = doc.modelspace().add_circle((5, 5), radius=2.5)
    assert entity_area(c) == pytest.approx(math.pi * 6.25)


def test_rectangle_with_outward_semicircle(doc):
    # 10 x 6 rectangle, right side bulges out as a semicircle (r = 3)
    pts = [(0, 0, 0), (10, 0, 1), (10, 6, 0), (0, 6, 0)]
    pl = doc.modelspace().add_lwpolyline(pts, format="xyb", close=True)
    assert entity_area(pl) == pytest.approx(60 + math.pi * 9 / 2, rel=1e-6)


def test_rectangle_with_inward_arc(doc):
    # same rectangle, right side bows inwards by a 90 degree arc (clockwise)
    b = -math.tan(math.radians(22.5))
    pts = [(0, 0, 0), (10, 0, b), (10, 6, 0), (0, 6, 0)]
    pl = doc.modelspace().add_lwpolyline(pts, format="xyb", close=True)
    assert entity_area(pl) == pytest.approx(60 - segment_area(6, b), rel=1e-6)


def test_bulge_on_closing_segment(doc):
    # the bulge on the last vertex belongs to the closing segment
    pts = [(0, 0, 0), (10, 0, 0), (10, 6, 0), (0, 6, 0.5)]
    pl = doc.modelspace().add_lwpolyline(pts, format="xyb", close=True)
    assert entity_area(pl) == pytest.approx(60 + segment_area(6, 0.5), rel=1e-6)


def test_open_polyline_has_no_area(doc):
    pl = doc.modelspace().add_lwpolyline([(0, 0), (1, 0), (1, 1)])
    with pytest.raises(ValueError):
        entity_area(pl)


def counts(doc, insert):
    return Counter(name for name, _, _ in expand_insert(insert))


def test_single_insert(doc):
    doc.blocks.new("LUM").add_circle((0, 0), 0.3)
    ins = doc.modelspace().add_blockref("LUM", (1, 1))
    assert counts(doc, ins) == {"LUM": 1}


def test_array_insert(doc):
    doc.blocks.new("LUM").add_circle((0, 0), 0.3)
    ins = doc.modelspace().add_blockref("LUM", (0, 0))
    ins.grid(size=(3, 4), spacing=(2.5, 3.0))  # 3 rows x 4 columns
    assert counts(doc, ins) == {"LUM": 12}


def test_nested_blocks(doc):
    doc.blocks.new("REC").add_circle((0, 0), 0.1)
    pod = doc.blocks.new("POD")
    pod.add_blockref("REC", (0, 0))
    pod.add_blockref("REC", (1, 0))
    room = doc.blocks.new("ROOM")
    room.add_blockref("POD", (0, 0))
    room.add_blockref("POD", (0, 5))
    ins = doc.modelspace().add_blockref("ROOM", (100, 0))
    assert counts(doc, ins) == {"ROOM": 1, "POD": 2, "REC": 4}


def test_nested_positions_are_world_coordinates(doc):
    doc.blocks.new("REC").add_circle((0, 0), 0.1)
    doc.blocks.new("POD").add_blockref("REC", (1, 0))
    ins = doc.modelspace().add_blockref("POD", (100, 50), dxfattribs={"rotation": 90})
    rec = [p for name, p, _ in expand_insert(ins) if name == "REC"][0]
    assert (rec.x, rec.y) == pytest.approx((100, 51))
