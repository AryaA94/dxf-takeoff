# dxf-takeoff

A Python command-line tool that does a **quantity take-off** from a DXF drawing: it measures
lengths, areas and block counts by layer, converts drawing units to metres, counts items
between two chainages along an alignment, and writes an Excel schedule with live formulas plus
a coloured markup of what was measured.

A take-off is the list of quantities (metres of curb, square metres of paving, number of light
fittings, number of sleepers) that a cost estimate is built from. This tool reads the drawing
geometry directly instead of measuring by hand on a PDF.

## Quickstart

```bash
git clone <this-repo-url> dxf-takeoff && cd dxf-takeoff
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -e .
python samples/make_samples.py
takeoff run samples/site.dxf --map samples/site_map.yaml --out site.xlsx --markup site.pdf
```

## How it works

1. **Mapping file.** A YAML file says which layer or block is which item, how to measure it
   (`length`, `area` or `count`), its unit (`m`, `m2`, `ea`), an optional waste factor
   and an optional rate. See [samples/site_map.yaml](samples/site_map.yaml):

   ```yaml
   items:
     - {name: Building pad, layer: PAD, measure: area, unit: m2, rate: 95}
     - {name: Curb, layer: CURB, measure: length, unit: m, waste: 0.05, rate: 60}
     - {name: Luminaire, block: LUM, measure: count, unit: ea}
   ```
2. **Measurement** ([src/takeoff/measure.py](src/takeoff/measure.py)).
   - LINE, ARC, CIRCLE and LWPOLYLINE lengths. A polyline segment with a *bulge* is an arc:
     bulge = tan(θ/4), so θ = 4·atan(|bulge|), r = chord / (2·sin(θ/2)) and the length is r·θ,
     computed exactly.
   - Areas of closed polylines and circles. Bulge segments are flattened into chords every 0.1°
     with points placed on the true circle, then the shoelace formula gives the area.
   - Block counts. Array inserts (MINSERT) count every copy, and nested blocks are counted
     recursively with their positions transformed to world coordinates.
3. **Units and layers** ([src/takeoff/units.py](src/takeoff/units.py),
   [src/takeoff/core.py](src/takeoff/core.py)). `$INSUNITS` gives metres per drawing unit; areas
   scale by its square. If it is unset the tool warns and assumes metres (override with
   `--assume-units mm`). Frozen and off layers are skipped unless `--include-hidden` is given.
   Entities on layers that the mapping does not cover are listed as **unmapped**, not dropped silently.
4. **Excel output** ([src/takeoff/excel.py](src/takeoff/excel.py)). The *Detail* sheet has one
   row per measured entity (handle, layer, type, quantity, x, y). The *Summary* sheet uses
   `SUMIF` over Detail, then gross = net × (1 + waste) and amount = gross × rate, so editing a
   Detail row or a rate in Excel recalculates everything. A plain "Net qty (tool check)" column
   holds the value the tool computed, so the formulas can be checked against it. *Unmapped* and
   *Info* sheets record skipped entities, units and warnings.
5. **Chainage** ([src/takeoff/stationing.py](src/takeoff/stationing.py)). Points are projected
   onto the alignment polyline to get their chainage, written as `10+250.000` for 10,250 m.
   Ranges are half-open (from ≤ ch < to), so back-to-back ranges never count an item twice.

   ```bash
   takeoff chainage samples/track.dxf --map samples/track_map.yaml --from 10+000 --to 10+500
   ```
   ```
   Alignment TRACK-CL: 10+000.000 to 11+000.000 (1,000.000 m)
     Sleeper from 10+000.000 to 10+500.000: 834 ea
   ```

## Sample drawings

[samples/make_samples.py](samples/make_samples.py) **generates** three synthetic drawings whose
quantities can be worked out by hand. They are not real project drawings. The hand calculations
are written out in [samples/expected.yaml](samples/expected.yaml).

| Sample | Units | What it contains |
|---|---|---|
| `track.dxf` | metres | 1,000 m straight alignment, a SLEEPER block every 0.6 m, a curve of two arcs (R500 × 30°, R1000 × 10°) |
| `site.dxf` | millimetres | building pad, lawn with a semicircular bulge edge, circular pond, curb lines and a bulged curb, a frozen layer, unmapped trees and text |
| `electrical.dxf` | **unset** | luminaires (3 × 4 array + 2 singles), receptacles (6 singles + 2 nested in each of 3 desk-pod blocks), cable runs with a bulge, floor area |

## Results

Tool output against the hand calculation for every sample, produced by:

```bash
python scripts/verify_samples.py
```

| Sample | Check | Unit | Hand calc | Tool | Difference | Pass |
|---|---|---|---|---|---|---|
| track | Track centreline (straight) | m | 1000 | 1000 | 0.0e+00 | yes |
| track | Track curve (arcs) | m | 436.332313 | 436.332313 | -1.4e-09 | yes |
| track | Sleeper | ea | 1667 | 1667 | 0.0e+00 | yes |
| track | Sleeper 10+000 to 10+500 | ea | 834 | 834 | 0.0e+00 | yes |
| track | Sleeper 10+100 to 10+200 | ea | 167 | 167 | 0.0e+00 | yes |
| track | units warning raised |  | False | False |  | yes |
| site | Building pad | m2 | 240 | 240 | 0.0e+00 | yes |
| site | Lawn | m2 | 74.137167 | 74.137160 | -7.2e-06 | yes |
| site | Pond | m2 | 19.634954 | 19.634954 | 8.5e-08 | yes |
| site | Curb | m | 53.607207 | 53.607207 | 3.5e-07 | yes |
| site | Old curb (frozen layer) | m | 0 | 0 | 0.0e+00 | yes |
| site | units warning raised |  | False | False |  | yes |
| site | skipped entities by layer |  | {'CURB-OLD': 1} | {'CURB-OLD': 1} |  | yes |
| site | unmapped entities by layer |  | {'TREES': 3, 'NOTES': 1} | {'TREES': 3, 'NOTES': 1} |  | yes |
| electrical | Office floor area | m2 | 600 | 600 | 0.0e+00 | yes |
| electrical | Luminaire | ea | 14 | 14 | 0.0e+00 | yes |
| electrical | Receptacle | ea | 12 | 12 | 0.0e+00 | yes |
| electrical | Desk pod | ea | 3 | 3 | 0.0e+00 | yes |
| electrical | Cable run | m | 29.424778 | 29.424778 | -3.9e-08 | yes |
| electrical | units warning raised |  | True | True |  | yes |

20/20 checks pass (relative tolerance 1e-06).

The Lawn difference (−7.2e-6 m² on 74.137 m²) comes from flattening the arc into chords, which
cut slightly inside a curve that bulges outward. The other non-zero differences come from the
hand values being rounded to six decimal places in `expected.yaml`.

The test suite (`pytest -q`) has 53 tests. One of them opens a generated workbook in LibreOffice
headless, recalculates it, and checks that the `SUMIF`, waste and amount formulas match the
tool's own sums. It is skipped if LibreOffice is not installed; CI installs it.

### Markup

`takeoff run ... --markup site.png`. Each item has its own colour; grey is geometry that was not
taken off (here the unmapped TREES layer).

![Site markup](docs/markup_site.png)
![Electrical markup](docs/markup_electrical.png)
![Track markup](docs/markup_track.png)

### Workbook

Summary sheet of `site.xlsx` after LibreOffice recalculated the formulas (rates are sample
values, **EXAMPLE ONLY, not real prices**):

![Workbook summary](docs/workbook_summary_site.png)

The images were made with:

```bash
for s in track site electrical; do takeoff run samples/$s.dxf --map samples/${s}_map.yaml --out out/$s.xlsx --markup docs/markup_$s.png; done
soffice --headless --convert-to png --outdir out out/site.xlsx   # then cropped
```

## Limitations

- Validated only against the three generated sample drawings above, not against real project
  drawings or against a commercial take-off package. It is not a replacement for Bluebeam,
  OpenRoads, MicroStation or an estimator's judgement.
- Entity types measured: LINE, ARC, CIRCLE, LWPOLYLINE (lengths); closed LWPOLYLINE and CIRCLE
  (areas); INSERT (counts). Old-style POLYLINE, SPLINE, ELLIPSE and HATCH are not measured; they
  are reported as unmapped or "cannot be measured" instead.
- Geometry inside block definitions is counted (as blocks) but not measured for length or area.
- Only model space is read; paper-space viewports and xrefs are ignored.
- Areas assume simple (non-self-intersecting) polygons and do not subtract islands or holes.
- Areas are computed in the XY plane; elevations and 3D geometry are ignored.
- Chainage queries support counted items only. The alignment must be a single line or
  polyline on one layer. Bulged alignment segments are flattened at 2° steps for chainage, so
  chainage on tight curves is approximate.
- With `$INSUNITS` unset the tool can only warn: it cannot know the true units.
- Rates in the samples are invented placeholders, **EXAMPLE ONLY, not real prices**.

## Project layout

```
src/takeoff/      measure.py  units.py  mapping.py  core.py  excel.py  stationing.py  markup.py  cli.py
samples/          make_samples.py, *_map.yaml, expected.yaml (DXFs are generated, not committed)
scripts/          verify_samples.py
tests/            pytest suite
docs/             markup and workbook images
```

## Environment used

Ubuntu 24.04.5 LTS, Python 3.13.18, LibreOffice 24.2.7.2; package versions pinned in
[requirements.txt](requirements.txt) (ezdxf 1.4.5, openpyxl 3.1.5, matplotlib 3.11.2, PyYAML 6.0.4,
pytest 9.2.0). CI runs on Python 3.12 and 3.13.

## License

MIT, see [LICENSE](LICENSE).

---

Built with assistance from Claude (Anthropic).
