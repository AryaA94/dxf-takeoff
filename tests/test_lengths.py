import math

import ezdxf
import pytest

from takeoff.measure import bulge_segment_length, entity_length


@pytest.fixture
def msp():
    return ezdxf.new().modelspace()


def test_line_3_4_5(msp):
    assert entity_length(msp.add_line((0, 0), (3, 4))) == pytest.approx(5.0)


def test_arc_quarter(msp):
    # r = 10, 90 degrees: 10 * pi / 2
    arc = msp.add_arc((0, 0), radius=10, start_angle=0, end_angle=90)
    assert entity_length(arc) == pytest.approx(5 * math.pi)


def test_arc_crossing_zero_degrees(msp):
    # 350 -> 10 degrees is a 20 degree sweep, not 340
    arc = msp.add_arc((0, 0), radius=6, start_angle=350, end_angle=10)
    assert entity_length(arc) == pytest.approx(6 * math.radians(20))


def test_circle_circumference(msp):
    assert entity_length(msp.add_circle((0, 0), radius=2)) == pytest.approx(4 * math.pi)


def test_open_polyline_straight(msp):
    pl = msp.add_lwpolyline([(0, 0), (12, 0), (12, 8)])
    assert entity_length(pl) == pytest.approx(20.0)


def test_closed_polyline_adds_closing_segment(msp):
    pl = msp.add_lwpolyline([(0, 0), (4, 0), (4, 3)], close=True)
    assert entity_length(pl) == pytest.approx(12.0)  # 4 + 3 + 5


def test_bulge_semicircle():
    # bulge 1 = 180 degrees; chord 6 -> r = 3, length = 3 * pi
    assert bulge_segment_length((0, 0), (6, 0), 1.0) == pytest.approx(3 * math.pi)


def test_bulge_sign_does_not_change_length():
    a = bulge_segment_length((0, 0), (6, 0), 0.5)
    b = bulge_segment_length((0, 0), (6, 0), -0.5)
    assert a == pytest.approx(b)


def test_bulge_quarter_circle():
    # theta = 90 deg -> bulge = tan(22.5 deg); chord 10 -> r = 10 / (2 sin 45) = 7.0711
    bulge = math.tan(math.radians(22.5))
    r = 10 / (2 * math.sin(math.radians(45)))
    assert bulge_segment_length((0, 0), (10, 0), bulge) == pytest.approx(r * math.pi / 2)


def test_polyline_with_bulge_segment(msp):
    # 5 m straight, then a semicircle with chord 4 (r = 2, length 2*pi)
    pl = msp.add_lwpolyline([(0, 0, 0), (5, 0, 1), (5, 4, 0)], format="xyb")
    assert entity_length(pl) == pytest.approx(5 + 2 * math.pi)


def test_matches_dense_sampling_of_true_arc():
    # independent check: sample points on the true circle and sum the chords.
    # (ezdxf.path is not used here: it approximates arcs with Bezier curves,
    # which is about 4e-5 relative error for this shape.)
    from ezdxf.math import Vec2, bulge_to_arc

    p1, p2, b = Vec2(7, 1), Vec2(9, 6), -0.8
    c, sa, ea, r = bulge_to_arc(p1, p2, b)
    sweep = (ea - sa) % (2 * math.pi)
    n = 20000
    pts = [c + Vec2.from_angle(sa + sweep * i / n, r) for i in range(n + 1)]
    sampled = sum(a.distance(q) for a, q in zip(pts, pts[1:]))
    assert bulge_segment_length(p1, p2, b) == pytest.approx(sampled, rel=1e-7)
