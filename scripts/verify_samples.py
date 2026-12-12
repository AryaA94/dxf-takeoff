"""Generate the sample drawings, run the take-off, and compare every quantity
with the hand calculation in samples/expected.yaml.

    python scripts/verify_samples.py            # prints a Markdown table
Exits with status 1 if any quantity is outside tolerance.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "samples"))

from make_samples import build_all  # noqa: E402

from takeoff.core import run_file  # noqa: E402
from takeoff.diff import diff_results  # noqa: E402
from takeoff.mapping import load_mapping  # noqa: E402
from takeoff.stationing import alignment_from_result, parse_station, quantity_between  # noqa: E402
from takeoff.zones import filter_zone, parse_polygon, parse_rect  # noqa: E402

STRETCH_KEYS = {"zones", "revision"}

REL_TOL = 1e-6


def close(a: float, b: float) -> bool:
    return abs(a - b) <= REL_TOL * max(1.0, abs(b))


def verify(outdir: Path) -> tuple[list[dict], bool]:
    expected = yaml.safe_load((ROOT / "samples" / "expected.yaml").read_text())
    paths = build_all(outdir)
    rows, ok = [], True

    def add(sample, what, unit, exp, got):
        nonlocal ok
        good = close(got, exp)
        ok &= good
        rows.append({"sample": sample, "item": what, "unit": unit, "expected": exp, "tool": got,
                     "diff": got - exp, "pass": good})

    for sample, spec in expected.items():
        if sample in STRETCH_KEYS:
            continue
        mapping = load_mapping(ROOT / "samples" / spec["mapping"])
        res = run_file(paths[sample], mapping)
        totals = res.totals()
        units = {i.name: i.unit for i in mapping.items}
        for item, q in spec["quantities"].items():
            add(sample, item, units[item], q["expected"], totals.get(item, 0.0))
        for ch in spec.get("chainage", []):
            al = alignment_from_result(res, mapping.alignment_layer, parse_station(mapping.start_chainage))
            got = quantity_between(res, al, ch["item"], parse_station(ch["from"]), parse_station(ch["to"]))
            add(sample, f"{ch['item']} {ch['from']} to {ch['to']}", "ea", ch["expected"], got)
        warned = any("$INSUNITS is unset" in w for w in res.warnings)
        ok &= warned == spec["units_warning"]
        rows.append({"sample": sample, "item": "units warning raised", "unit": "", "expected": spec["units_warning"],
                     "tool": warned, "diff": "", "pass": warned == spec["units_warning"]})
        for key, attr in (("skipped", "skipped"), ("unmapped", "unmapped")):
            if key in spec:
                got = dict(res.skipped) if attr == "skipped" else {}
                if attr == "unmapped":
                    for (layer, _), n in res.unmapped.items():
                        got[layer] = got.get(layer, 0) + n
                good = got == spec[key]
                ok &= good
                rows.append({"sample": sample, "item": f"{key} entities by layer", "unit": "",
                             "expected": spec[key], "tool": got, "diff": "", "pass": good})
    for z in expected.get("zones", []):
        spec = expected[z["sample"]]
        mapping = load_mapping(ROOT / "samples" / spec["mapping"])
        poly = parse_rect(z["rect"]) if "rect" in z else parse_polygon(z["poly"])
        label = f"zone rect {z['rect']}" if "rect" in z else f"zone poly {z['poly']}"
        totals = filter_zone(run_file(paths[z["sample"]], mapping), poly).totals()
        units = {i.name: i.unit for i in mapping.items}
        for item, exp in z["quantities"].items():
            add(z["sample"], f"{item} ({label})", units[item], exp, totals.get(item, 0.0))

    rev = expected.get("revision")
    if rev:
        mapping = load_mapping(ROOT / "samples" / rev["mapping"])
        changes = diff_results(run_file(paths[rev["old"]], mapping), run_file(paths[rev["new"]], mapping), mapping)
        by_name = {c.item: c for c in changes}
        for item, (old, new) in rev["changes"].items():
            c = by_name[item]
            add(f"{rev['old']} -> {rev['new']}", f"{item} change", c.unit, new - old, c.delta)
    return rows, ok


def fmt(v):
    if isinstance(v, bool) or isinstance(v, dict) or v == "":
        return str(v)
    if isinstance(v, float) and not v.is_integer():
        return f"{v:.6f}"
    return f"{v:g}" if isinstance(v, float) else str(v)


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        rows, ok = verify(Path(d))
    print("| Sample | Check | Unit | Hand calc | Tool | Difference | Pass |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        diff = r["diff"] if r["diff"] == "" else f"{r['diff']:.1e}"
        print(f"| {r['sample']} | {r['item']} | {r['unit']} | {fmt(r['expected'])} | {fmt(r['tool'])} | {diff} | "
              f"{'yes' if r['pass'] else 'NO'} |")
    print(f"\n{sum(r['pass'] for r in rows)}/{len(rows)} checks pass (relative tolerance {REL_TOL:g}).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
