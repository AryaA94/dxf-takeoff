"""Geometry measurements for single DXF entities, in drawing units.

Unit conversion to metres happens later (see units.py), so every function
here works in whatever units the drawing was drawn in.
"""

from __future__ import annotations

import math

from ezdxf.entities import DXFEntity

LENGTH_TYPES = {"LINE", "ARC", "CIRCLE", "LWPOLYLINE"}


def bulge_segment_length(p1, p2, bulge: float) -> float:
    """Length of one polyline segment from p1 to p2.

    A bulge is tan(theta / 4), where theta is the included angle of the arc.
    bulge = 0 is a straight segment, bulge = 1 is a semicircle. The sign only
    says which side the arc bows towards, so it does not change the length.
    """
    chord = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    if bulge == 0 or chord == 0:
        return chord
    theta = 4.0 * math.atan(abs(bulge))
    radius = chord / (2.0 * math.sin(theta / 2.0))
    return radius * theta


def lwpolyline_length(pl) -> float:
    pts = list(pl.get_points("xyb"))
    n = len(pts)
    seg_count = n if pl.closed else n - 1
    total = 0.0
    for i in range(seg_count):
        x1, y1, b = pts[i]
        x2, y2, _ = pts[(i + 1) % n]
        total += bulge_segment_length((x1, y1), (x2, y2), b)
    return total


def arc_length(arc) -> float:
    sweep = (arc.dxf.end_angle - arc.dxf.start_angle) % 360.0
    if sweep == 0:  # a zero sweep in DXF means a full circle
        sweep = 360.0
    return arc.dxf.radius * math.radians(sweep)


def entity_length(e: DXFEntity) -> float:
    """Length of a LINE, ARC, CIRCLE or LWPOLYLINE in drawing units."""
    t = e.dxftype()
    if t == "LINE":
        return math.dist(e.dxf.start, e.dxf.end)
    if t == "ARC":
        return arc_length(e)
    if t == "CIRCLE":
        return 2.0 * math.pi * e.dxf.radius
    if t == "LWPOLYLINE":
        return lwpolyline_length(e)
    raise ValueError(f"cannot measure length of {t}")
