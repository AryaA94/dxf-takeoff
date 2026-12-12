"""Zone filters: keep only rows whose reference point lies inside a rectangle or polygon.

Entities are kept or dropped whole; nothing is clipped at the zone boundary.
The reference point is the insert point for blocks and the centre of the
bounding box for lines, arcs, polylines and circles.
"""

from __future__ import annotations

from dataclasses import replace

from .core import Result, Row


def parse_rect(text: str) -> list[tuple[float, float]]:
    """'x1,y1,x2,y2' (metres) -> polygon of its four corners."""
    try:
        x1, y1, x2, y2 = (float(v) for v in text.split(","))
    except ValueError:
        raise ValueError(f"rectangle must be 'x1,y1,x2,y2', got '{text}'") from None
    xa, xb, ya, yb = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
    return [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]


def parse_polygon(text: str) -> list[tuple[float, float]]:
    """'x,y;x,y;x,y' (metres, at least 3 points) -> polygon."""
    try:
        pts = [tuple(float(v) for v in p.split(",")) for p in text.split(";") if p.strip()]
    except ValueError:
        raise ValueError(f"polygon must be 'x,y;x,y;x,y', got '{text}'") from None
    if len(pts) < 3 or any(len(p) != 2 for p in pts):
        raise ValueError("polygon needs at least 3 'x,y' points")
    return pts


def point_in_polygon(p, poly) -> bool:
    """Ray casting. Points exactly on an edge count as inside."""
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        # on-edge check (collinear and within the segment's box)
        cross = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if abs(cross) < 1e-9 and min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9 \
                and min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9:
            return True
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xi:
                inside = not inside
    return inside


def reference_point(row: Row) -> tuple[float, float]:
    if len(row.geometry) < 2:
        return row.x, row.y
    xs = [p[0] for p in row.geometry]
    ys = [p[1] for p in row.geometry]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def filter_zone(result: Result, poly) -> Result:
    rows = [r for r in result.rows if point_in_polygon(reference_point(r), poly)]
    dropped = len(result.rows) - len(rows)
    warnings = result.warnings + [f"zone filter kept {len(rows)} of {len(result.rows)} measured rows ({dropped} outside)"]
    return replace(result, rows=rows, warnings=warnings)
