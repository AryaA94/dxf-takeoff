"""Command line: takeoff run ... and takeoff chainage ..."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import run_file
from .mapping import load_mapping
from .stationing import alignment_from_result, format_station, parse_station, quantity_between


def _common(p):
    p.add_argument("drawing", help="DXF file")
    p.add_argument("--map", required=True, help="mapping.yaml")
    p.add_argument("--include-hidden", action="store_true", help="also measure frozen and off layers")
    p.add_argument("--assume-units", help="units to use when $INSUNITS is unset, e.g. mm or m")
    z = p.add_mutually_exclusive_group()
    z.add_argument("--zone-rect", help="only take off inside x1,y1,x2,y2 (metres); use --zone-rect=... if it starts with -")
    z.add_argument("--zone-poly", help="only take off inside polygon x,y;x,y;x,y (metres)")


def _zone(args):
    from .zones import parse_polygon, parse_rect

    if getattr(args, "zone_rect", None):
        return parse_rect(args.zone_rect)
    if getattr(args, "zone_poly", None):
        return parse_polygon(args.zone_poly)
    return None


def _load(args):
    mapping = load_mapping(args.map)
    result = run_file(args.drawing, mapping, include_hidden=args.include_hidden, assume_units=args.assume_units)
    zone = _zone(args)
    if zone:
        from .zones import filter_zone

        result = filter_zone(result, zone)
    for w in result.warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    return mapping, result


def cmd_run(args) -> int:
    from .excel import write_workbook

    mapping, result = _load(args)
    totals = result.totals()
    width = max(len(i.name) for i in mapping.items)
    print(f"Drawing units: {result.unit_name}")
    for item in mapping.items:
        q = totals.get(item.name, 0.0)
        print(f"  {item.name:<{width}}  {q:>14,.3f} {item.unit}")
    if args.out:
        write_workbook(result, mapping, args.out, drawing=Path(args.drawing).name)
        print(f"wrote {args.out}")
    if args.markup:
        from .markup import draw_markup

        draw_markup(result, mapping, args.markup, title=Path(args.drawing).name)
        print(f"wrote {args.markup}")
    return 0


def cmd_chainage(args) -> int:
    mapping, result = _load(args)
    layer = args.alignment_layer or mapping.alignment_layer
    if not layer:
        raise ValueError("no alignment layer: set alignment.layer in the mapping or pass --alignment-layer")
    start = parse_station(args.start if args.start is not None else mapping.start_chainage)
    al = alignment_from_result(result, layer, start)
    print(f"Alignment {layer}: {format_station(al.start)} to {format_station(al.start + al.length)} "
          f"({al.length:,.3f} m)")
    a, b = parse_station(args.from_), parse_station(args.to)
    items = [args.item] if args.item else [i.name for i in mapping.items if i.measure == "count"]
    for name in items:
        q = quantity_between(result, al, name, a, b, max_offset=args.max_offset)
        print(f"  {name} from {format_station(a)} to {format_station(b)}: {q:g} ea")
    return 0


def cmd_diff(args) -> int:
    from .diff import diff_results, format_diff

    mapping = load_mapping(args.map)
    kw = dict(include_hidden=args.include_hidden, assume_units=args.assume_units)
    old, new = run_file(args.old, mapping, **kw), run_file(args.new, mapping, **kw)
    zone = _zone(args)
    if zone:
        from .zones import filter_zone

        old, new = filter_zone(old, zone), filter_zone(new, zone)
    changes = diff_results(old, new, mapping)
    print(f"Rev A: {Path(args.old).name}   Rev B: {Path(args.new).name}")
    print(format_diff(changes, only_changed=args.only_changed))
    n = sum(1 for c in changes if c.delta != 0)
    print(f"{n} of {len(changes)} items changed")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="takeoff", description="Quantity take-off from DXF drawings")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="measure a drawing and write the report")
    _common(run)
    run.add_argument("--out", help="Excel report (.xlsx)")
    run.add_argument("--markup", help="markup image (.pdf or .png)")
    run.set_defaults(func=cmd_run)
    ch = sub.add_parser("chainage", help="count items between two chainages")
    _common(ch)
    ch.add_argument("--from", dest="from_", required=True, help="e.g. 10+000")
    ch.add_argument("--to", required=True, help="e.g. 10+500")
    ch.add_argument("--item", help="item name (default: every counted item)")
    ch.add_argument("--alignment-layer")
    ch.add_argument("--start", help="chainage of the alignment start, e.g. 10+000")
    ch.add_argument("--max-offset", type=float, help="ignore items further than this from the alignment (m)")
    ch.set_defaults(func=cmd_chainage)
    df = sub.add_parser("diff", help="compare quantities between two drawing revisions")
    df.add_argument("old", help="earlier revision (DXF)")
    df.add_argument("new", help="later revision (DXF)")
    df.add_argument("--map", required=True, help="mapping.yaml")
    df.add_argument("--include-hidden", action="store_true")
    df.add_argument("--assume-units")
    dz = df.add_mutually_exclusive_group()
    dz.add_argument("--zone-rect")
    dz.add_argument("--zone-poly")
    df.add_argument("--only-changed", action="store_true", help="hide items with no change")
    df.set_defaults(func=cmd_diff)
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
