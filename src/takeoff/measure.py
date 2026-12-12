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


# ---------------------------------------------------------------- areas

AREA_TYPES = {"LWPOLYLINE", "CIRCLE"}
ARC_STEP_DEG = 0.1  # flattening step: area error per arc is ~1e-7 relative


def flatten_lwpolyline(pl, step_deg: float = ARC_STEP_DEG) -> list[tuple[float, float]]:
    """Vertices of the polyline with every bulge replaced by short chords.

    Points are placed on the true circle (from ezdxf.math.bulge_to_arc), so
    the only error is the chord-vs-arc gap, which shrinks with step_deg.
    """
    from ezdxf.math import Vec2, bulge_to_arc

    pts = list(pl.get_points("xyb"))
    n = len(pts)
    seg_count = n if pl.closed else n - 1
    out: list[tuple[float, float]] = [(pts[0][0], pts[0][1])]
    for i in range(seg_count):
        x1, y1, b = pts[i]
        x2, y2, _ = pts[(i + 1) % n]
        if b != 0 and (x1, y1) != (x2, y2):
            c, sa, ea, r = bulge_to_arc(Vec2(x1, y1), Vec2(x2, y2), b)
            sweep = (ea - sa) % (2 * math.pi)
            k = max(2, math.ceil(math.degrees(sweep) / step_deg))
            # bulge_to_arc always returns a counter-clockwise arc; walk it
            # backwards when the bulge is negative (clockwise segment)
            for j in range(1, k):
                t = j / k if b > 0 else 1 - j / k
                p = c + Vec2.from_angle(sa + sweep * t, r)
                out.append((p.x, p.y))
        out.append((x2, y2))
    return out


def shoelace_area(pts) -> float:
    """Unsigned area of a simple polygon. The closing edge is implied."""
    s = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def is_closed(pl) -> bool:
    if pl.closed:
        return True
    pts = list(pl.get_points("xy"))
    return len(pts) > 2 and math.dist(pts[0], pts[-1]) < 1e-9


def entity_area(e: DXFEntity) -> float:
    """Area of a closed LWPOLYLINE or a CIRCLE in drawing units squared."""
    t = e.dxftype()
    if t == "CIRCLE":
        return math.pi * e.dxf.radius ** 2
    if t == "LWPOLYLINE":
        if not is_closed(e):
            raise ValueError("polyline is not closed, so it has no area")
        return shoelace_area(flatten_lwpolyline(e))
    raise ValueError(f"cannot measure area of {t}")


# ---------------------------------------------------------------- counts


def expand_insert(insert, depth: int = 0, max_depth: int = 16):
    """Yield (block_name, wcs_point, depth) for an INSERT and everything nested in it.

    Array (MINSERT) inserts are expanded into one entry per copy. Nested
    INSERTs inside the block definition are visited recursively with their
    positions transformed into world coordinates.
    """
    if depth > max_depth:
        raise RecursionError("block nesting deeper than max_depth")
    for copy in insert.multi_insert():  # yields itself when it is not an array
        yield copy.dxf.name, copy.dxf.insert, depth
        for child in copy.virtual_entities():
            if child.dxftype() == "INSERT":
                yield from expand_insert(child, depth + 1, max_depth)
