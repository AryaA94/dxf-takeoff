"""Chainage (stationing) along an alignment polyline.

Chainage is the distance measured along the alignment from its start,
plus a start value. It is written as kilometres + metres: 10,250 m is
"10+250.000".
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .core import Result

_STATION = re.compile(r"^\s*(-?)(\d+)\+(\d{1,3}(?:\.\d*)?)\s*$")


def format_station(chainage_m: float) -> str:
    """10250.0 -> '10+250.000'. Rounded to the millimetre first so 999.9996 m
    becomes '1+000.000' and never '0+1000.000'."""
    mm = round(abs(chainage_m) * 1000)
    km, rest_mm = divmod(mm, 1_000_000)
    sign = "-" if chainage_m < 0 and mm else ""
    return f"{sign}{km}+{rest_mm / 1000:07.3f}"


def parse_station(text: str) -> float:
    """'10+250.000' -> 10250.0. A plain number such as '10250' is accepted too."""
    m = _STATION.match(str(text))
    if not m:
        try:
            return float(text)
        except ValueError:
            raise ValueError(f"not a station: '{text}' (expected e.g. 10+250.000)") from None
    sign, km, metres = m.groups()
    if float(metres) >= 1000:
        raise ValueError(f"metres part of '{text}' must be below 1000")
    value = int(km) * 1000 + float(metres)
    return -value if sign else value


@dataclass
class Alignment:
    points: list[tuple[float, float]]  # metres, in drawing order
    start: float = 0.0  # chainage of the first point

    @property
    def length(self) -> float:
        return sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:]))

    def locate(self, p) -> tuple[float, float]:
        """(chainage, offset) of point p: project it onto the nearest segment."""
        best = (math.inf, 0.0)
        run = 0.0
        for a, b in zip(self.points, self.points[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            seg = math.hypot(dx, dy)
            if seg == 0:
                continue
            t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (seg * seg)
            t = min(1.0, max(0.0, t))
            q = (a[0] + t * dx, a[1] + t * dy)
            off = math.dist(p, q)
            if off < best[0]:
                best = (off, run + t * seg)
            run += seg
        return self.start + best[1], best[0]


def alignment_from_result(result: Result, layer: str, start: float) -> Alignment:
    """Build the alignment from the one measured polyline/line on `layer`."""
    geoms = [r.geometry for r in result.rows if r.layer == layer and len(r.geometry) >= 2]
    if len(geoms) != 1:
        raise ValueError(f"alignment layer '{layer}' must hold exactly one measured line or polyline, found {len(geoms)}")
    return Alignment(geoms[0], start)


def quantity_between(result: Result, alignment: Alignment, item: str, ch_from: float, ch_to: float,
                     max_offset: float | None = None) -> float:
    """Count of a point item (block inserts) with ch_from <= chainage < ch_to.

    Half-open interval, so back-to-back ranges never count a sleeper twice.
    """
    if ch_to <= ch_from:
        raise ValueError("'to' chainage must be greater than 'from'")
    total = 0.0
    found = False
    for r in result.rows:
        if r.item != item:
            continue
        found = True
        if r.unit != "ea":
            raise ValueError(f"'{item}' is measured in {r.unit}; chainage queries support counted items only")
        ch, off = alignment.locate((r.x, r.y))
        if max_offset is not None and off > max_offset:
            continue
        if ch_from <= ch < ch_to:
            total += r.quantity
    if not found:
        raise ValueError(f"no rows for item '{item}'")
    return total
