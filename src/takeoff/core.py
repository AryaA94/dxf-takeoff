"""Run a take-off: walk the drawing, match entities to items, measure in metres."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

import ezdxf

from .mapping import Item, Mapping
from .measure import AREA_TYPES, LENGTH_TYPES, entity_area, entity_length, expand_insert, flatten_lwpolyline, is_closed
from .units import scale_to_metres


@dataclass
class Row:
    item: str
    handle: str
    layer: str
    dxftype: str
    quantity: float  # metres, square metres or each
    unit: str
    x: float  # metres
    y: float
    geometry: list[tuple[float, float]] = field(default_factory=list, repr=False)


@dataclass
class Result:
    rows: list[Row]
    unmapped: Counter  # (layer, type) -> count
    skipped: Counter  # layer -> count of entities on frozen/off layers
    not_measurable: Counter  # (item, type) -> count
    warnings: list[str]
    unit_name: str
    scale: float
    unmapped_geometry: list[list[tuple[float, float]]] = field(default_factory=list, repr=False)

    def totals(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for r in self.rows:
            out[r.item] = out.get(r.item, 0.0) + r.quantity
        return out


def _geometry(e) -> list[tuple[float, float]]:
    """Polyline of points (drawing units) used for the markup and chainage."""
    t = e.dxftype()
    if t == "LINE":
        return [tuple(e.dxf.start)[:2], tuple(e.dxf.end)[:2]]
    if t == "LWPOLYLINE":
        pts = flatten_lwpolyline(e, step_deg=2.0)
        return pts + pts[:1] if e.closed else pts
    if t in ("ARC", "CIRCLE"):
        c, r = e.dxf.center, e.dxf.radius
        if t == "CIRCLE":
            a0, sweep = 0.0, 360.0
        else:
            a0 = e.dxf.start_angle
            sweep = (e.dxf.end_angle - a0) % 360.0 or 360.0
        n = max(8, int(sweep / 2))
        return [
            (c.x + r * math.cos(math.radians(a0 + sweep * k / n)), c.y + r * math.sin(math.radians(a0 + sweep * k / n)))
            for k in range(n + 1)
        ]
    if t == "INSERT":
        return [tuple(e.dxf.insert)[:2]]
    return []


def _measure(item: Item, e) -> float | None:
    """Quantity in drawing units, or None if this entity cannot give that measure."""
    t = e.dxftype()
    if item.measure == "count":
        return 1.0
    if item.measure == "length" and t in LENGTH_TYPES:
        return entity_length(e)
    if item.measure == "area" and t in AREA_TYPES:
        if t == "LWPOLYLINE" and not is_closed(e):
            return None
        return entity_area(e)
    return None


def run_takeoff(doc, mapping: Mapping, include_hidden: bool = False, assume_units: str | None = None) -> Result:
    f, unit_name, warnings = scale_to_metres(doc, assume_units)
    rows: list[Row] = []
    unmapped: Counter = Counter()
    skipped: Counter = Counter()
    not_measurable: Counter = Counter()
    unmapped_geom = []

    def scaled(pts):
        return [(x * f, y * f) for x, y in pts]

    for e in doc.modelspace():
        layer_name = e.dxf.layer
        layer = doc.layers.get(layer_name) if doc.layers.has_entry(layer_name) else None
        if layer is not None and (layer.is_frozen() or layer.is_off()) and not include_hidden:
            skipped[layer_name] += 1
            continue

        t = e.dxftype()
        matched = False
        if t == "INSERT":
            layer_items = [i for i in mapping.items_for_layer(layer_name) if i.measure == "count"]
            for name, pt, depth in expand_insert(e):
                hits = mapping.items_for_block(name, layer_name)
                if depth == 0:
                    hits = hits + layer_items
                for item in hits:
                    matched = True
                    rows.append(Row(item.name, e.dxf.handle, layer_name, "INSERT" if depth == 0 else f"INSERT (nested {name})",
                                    1.0, item.unit, pt.x * f, pt.y * f, [(pt.x * f, pt.y * f)]))
        else:
            for item in mapping.items_for_layer(layer_name):
                q = _measure(item, e)
                if q is None:
                    not_measurable[(item.name, t)] += 1
                    continue
                matched = True
                geom = scaled(_geometry(e))
                q = q * f if item.measure == "length" else q * f * f if item.measure == "area" else q
                x, y = geom[0] if geom else (0.0, 0.0)
                rows.append(Row(item.name, e.dxf.handle, layer_name, t, q, item.unit, x, y, geom))
        if not matched:
            unmapped[(layer_name, t)] += 1
            g = _geometry(e)
            if g:
                unmapped_geom.append(scaled(g))

    if unmapped:
        n = sum(unmapped.values())
        layers = sorted({layer for layer, _ in unmapped})
        warnings.append(f"{n} entities were not taken off (unmapped) on layers: {', '.join(layers)}")
    if skipped:
        warnings.append(f"skipped {sum(skipped.values())} entities on frozen/off layers: {', '.join(sorted(skipped))}")
    for (item, t), n in sorted(not_measurable.items()):
        warnings.append(f"item '{item}': {n} {t} entities on its layer cannot be measured that way")
    return Result(rows, unmapped, skipped, not_measurable, warnings, unit_name, f, unmapped_geom)


def run_file(path, mapping: Mapping, **kwargs) -> Result:
    return run_takeoff(ezdxf.readfile(path), mapping, **kwargs)
