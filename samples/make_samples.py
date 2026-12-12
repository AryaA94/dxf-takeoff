"""Generate the three sample drawings. The geometry is chosen so every
quantity can be worked out by hand (see expected.yaml).

    python samples/make_samples.py [outdir]
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import ezdxf

HERE = Path(__file__).resolve().parent


def track(path: Path) -> None:
    """Metres. 1,000 m straight alignment, sleepers every 0.6 m, two-arc curve."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6
    sleeper = doc.blocks.new("SLEEPER")  # 2.6 m x 0.25 m outline
    sleeper.add_lwpolyline([(-0.125, -1.3), (0.125, -1.3), (0.125, 1.3), (-0.125, 1.3)], close=True)
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (1000, 0)], dxfattribs={"layer": "TRACK-CL"})
    for i in range(1667):  # x = 0.0, 0.6, ... 999.6
        msp.add_blockref("SLEEPER", (i * 0.6, 0), dxfattribs={"layer": "SLEEPERS"})
    # curve leaving the end of the straight: R = 500 m for 30 deg, then R = 1000 m for 10 deg
    c1 = (1000.0, 500.0)
    msp.add_arc(c1, 500, 270, 300, dxfattribs={"layer": "TRACK-CURVE"})
    end1 = (c1[0] + 500 * math.cos(math.radians(300)), c1[1] + 500 * math.sin(math.radians(300)))
    c2 = (end1[0] - 1000 * math.cos(math.radians(300)), end1[1] - 1000 * math.sin(math.radians(300)))
    msp.add_arc(c2, 1000, 300, 310, dxfattribs={"layer": "TRACK-CURVE"})
    doc.saveas(path)


def site(path: Path, rev: str = "A") -> None:
    """Millimetres (to exercise unit conversion).

    Revision B (for the diff mode): building pad widened from 20 m to 24 m,
    the 30 m curb line extended to 36 m, the pond removed.
    """
    pad_w = 24000 if rev == "B" else 20000
    curb_end = 36000 if rev == "B" else 30000
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    doc.layers.add("CURB-OLD").freeze()
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (pad_w, 0), (pad_w, 12000), (0, 12000)], close=True, dxfattribs={"layer": "PAD"})
    lawn = [(30000, 0, 0), (40000, 0, 1.0), (40000, 6000, 0), (30000, 6000, 0)]  # bulge 1 = semicircle
    msp.add_lwpolyline(lawn, format="xyb", close=True, dxfattribs={"layer": "LAWN"})
    if rev == "A":
        msp.add_circle((25000, 20000), 2500, dxfattribs={"layer": "POND"})
    msp.add_line((0, -2000), (curb_end, -2000), dxfattribs={"layer": "CURB"})
    msp.add_line((0, -4000), (12500, -4000), dxfattribs={"layer": "CURB"})
    b = math.tan(math.radians(90) / 4)  # 90 degree arc
    msp.add_lwpolyline([(50000, 0, b), (60000, 0, 0)], format="xyb", dxfattribs={"layer": "CURB"})
    msp.add_line((0, -6000), (100000, -6000), dxfattribs={"layer": "CURB-OLD"})  # frozen: skipped
    for x in (5000, 10000, 15000):
        msp.add_circle((x, 16000), 1500, dxfattribs={"layer": "TREES"})  # not in mapping
    msp.add_text("SITE PLAN - SAMPLE", dxfattribs={"layer": "NOTES", "insert": (0, 25000), "height": 800})
    doc.saveas(path)


def electrical(path: Path) -> None:
    """Units deliberately left unset ($INSUNITS = 0); geometry is in metres."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 0
    doc.blocks.new("LUM").add_lwpolyline([(-0.6, -0.3), (0.6, -0.3), (0.6, 0.3), (-0.6, 0.3)], close=True)
    doc.blocks.new("REC").add_circle((0, 0), 0.15)
    pod = doc.blocks.new("DESK-POD")
    pod.add_lwpolyline([(0, 0), (3, 0), (3, 1.5), (0, 1.5)], close=True)
    pod.add_blockref("REC", (0.5, 0.2))
    pod.add_blockref("REC", (2.5, 0.2))
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (30, 0), (30, 20), (0, 20)], close=True, dxfattribs={"layer": "A-AREA"})
    grid = msp.add_blockref("LUM", (4.5, 5), dxfattribs={"layer": "E-LIGHT"})
    grid.grid(size=(3, 4), spacing=(5, 6))  # 3 rows x 4 columns = 12
    msp.add_blockref("LUM", (27, 17), dxfattribs={"layer": "E-LIGHT"})
    msp.add_blockref("LUM", (27, 3), dxfattribs={"layer": "E-LIGHT"})
    for pt in [(0.3, 4), (0.3, 10), (0.3, 16), (29.7, 4), (29.7, 10), (29.7, 16)]:
        msp.add_blockref("REC", pt, dxfattribs={"layer": "E-POWER"})
    for pt in [(8, 2), (14, 2), (20, 2)]:
        msp.add_blockref("DESK-POD", pt, dxfattribs={"layer": "E-POWER"})
    msp.add_lwpolyline([(0, 0), (12, 0), (12, 8)], dxfattribs={"layer": "E-CABLE"})
    msp.add_lwpolyline([(0, 10, -1.0), (6, 10, 0)], format="xyb", dxfattribs={"layer": "E-CABLE"})
    doc.saveas(path)


def site_rev_b(path: Path) -> None:
    site(path, rev="B")


SAMPLES = {"track": track, "site": site, "site_rev_b": site_rev_b, "electrical": electrical}


def build_all(outdir: Path) -> dict[str, Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, fn in SAMPLES.items():
        p = outdir / f"{name}.dxf"
        fn(p)
        paths[name] = p
    return paths


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    for name, p in build_all(out).items():
        print(f"wrote {p}")
