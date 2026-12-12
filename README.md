# dxf-takeoff

A Python command-line tool that does a **quantity take-off** from a DXF drawing: it measures
lengths, areas and block counts by layer, converts drawing units to metres, counts items
between two chainages along an alignment, filters by zone, compares two drawing revisions, and writes an Excel schedule with live formulas plus
a coloured markup of what was measured. An optional Streamlit web page does the same from a browser.

**Live demo:** https://dxf-takeoff-tanjmbp3uezlm2uyyvzgyf.streamlit.app (free hosting, so it may take
a minute to wake up). Pick one of the generated sample drawings or upload your own DXF and mapping.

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

## Zones, revision diff and web GUI

**Zone filter.** Take off only part of a drawing, with a rectangle or any polygon in metres.
An entity is kept whole if its reference point (insert point for blocks, bounding-box centre
otherwise) is inside or on the edge; nothing is clipped.

```bash
takeoff run samples/electrical.dxf --map samples/electrical_map.yaml --zone-poly "0,0;15,0;15,20;0,20"
takeoff run samples/site.dxf --map samples/site_map.yaml --zone-rect=-1,-5,45,13
```

**Revision diff.** Drawings get revised; this lists what changed per item between two revisions
measured with the same mapping.

```bash
takeoff diff samples/site.dxf samples/site_rev_b.dxf --map samples/site_map.yaml
```
```
Rev A: site.dxf   Rev B: site_rev_b.dxf
  Item                            Rev A         Rev B        Change         %
  Building pad                  240.000       288.000       +48.000    +20.0%  m2
  Lawn                           74.137        74.137        +0.000     +0.0%  m2
  Pond                           19.635         0.000       -19.635   -100.0%  m2
  Curb                           53.607        59.607        +6.000    +11.2%  m
  Old curb (frozen layer)         0.000         0.000        +0.000            m
3 of 5 items changed
```

**Web GUI (optional).** Upload a DXF and a mapping, see the summary and markup, download the
Excel report, or pick a built-in sample drawing. A hosted copy is linked at the top; to run it
on your own machine after the Quickstart:

```bash
pip install -r requirements-gui.txt
streamlit run app/streamlit_app.py
```

It opens at http://localhost:8501. Use the generated files in `samples/` (for example
`electrical.dxf` with `electrical_map.yaml`) to see how it should work; the screenshot below shows
that case.

To host it for free on Streamlit Community Cloud: sign in at share.streamlit.io with GitHub,
create an app from this repo with main file `app/streamlit_app.py`, and pick Python 3.12 or newer
in the advanced settings. It installs [app/requirements.txt](app/requirements.txt).

![Streamlit app](docs/gui_electrical.png)

## Sample drawings

[samples/make_samples.py](samples/make_samples.py) **generates** four synthetic drawings whose
quantities can be worked out by hand. They are not real project drawings. The hand calculations
are written out in [samples/expected.yaml](samples/expected.yaml).

| Sample | Units | What it contains |
|---|---|---|
| `track.dxf` | metres | 1,000 m straight alignment, a SLEEPER block every 0.6 m, a curve of two arcs (R500 × 30°, R1000 × 10°) |
| `site.dxf` | millimetres | building pad, lawn with a semicircular bulge edge, circular pond, curb lines and a bulged curb, a frozen layer, unmapped trees and text |
| `site_rev_b.dxf` | millimetres | revision B of the site plan for the diff: pad widened 20 m → 24 m, a curb line extended 30 m → 36 m, pond removed |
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
| site | Building pad (zone rect -1,-5,45,13) | m2 | 240 | 240 | 0.0e+00 | yes |
| site | Lawn (zone rect -1,-5,45,13) | m2 | 74.137167 | 74.137160 | -7.2e-06 | yes |
| site | Pond (zone rect -1,-5,45,13) | m2 | 0 | 0 | 0.0e+00 | yes |
| site | Curb (zone rect -1,-5,45,13) | m | 42.500000 | 42.500000 | 0.0e+00 | yes |
| electrical | Office floor area (zone poly 0,0;15,0;15,20;0,20) | m2 | 600 | 600 | 0.0e+00 | yes |
| electrical | Luminaire (zone poly 0,0;15,0;15,20;0,20) | ea | 6 | 6 | 0.0e+00 | yes |
| electrical | Receptacle (zone poly 0,0;15,0;15,20;0,20) | ea | 6 | 6 | 0.0e+00 | yes |
| electrical | Desk pod (zone poly 0,0;15,0;15,20;0,20) | ea | 2 | 2 | 0.0e+00 | yes |
| electrical | Cable run (zone poly 0,0;15,0;15,20;0,20) | m | 29.424778 | 29.424778 | -3.9e-08 | yes |
| site -> site_rev_b | Building pad change | m2 | 48 | 48 | 0.0e+00 | yes |
| site -> site_rev_b | Lawn change | m2 | 0 | 0 | 0.0e+00 | yes |
| site -> site_rev_b | Pond change | m2 | -19.634954 | -19.634954 | -8.5e-08 | yes |
| site -> site_rev_b | Curb change | m | 6 | 6 | 0.0e+00 | yes |
| site -> site_rev_b | Old curb (frozen layer) change | m | 0 | 0 | 0.0e+00 | yes |

34/34 checks pass (relative tolerance 1e-06).

The Lawn difference (−7.2e-6 m² on 74.137 m²) comes from flattening the arc into chords, which
cut slightly inside a curve that bulges outward. The other non-zero differences come from the
hand values being rounded to six decimal places in `expected.yaml`.

The test suite (`pytest -q`) has 71 tests. One of them opens a generated workbook in LibreOffice
headless, recalculates it, and checks that the `SUMIF`, waste and amount formulas match the
tool's own sums. It is skipped if LibreOffice is not installed; CI installs it. Another starts the
Streamlit app headless and checks it loads (skipped if Streamlit is not installed).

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

- Validated only against the four generated sample drawings above, not against real project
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
- Zone filters keep or drop whole entities by one reference point; a long line crossing the
  zone boundary is not split, so its full length is counted or not at all.
- The revision diff compares item totals only. It does not match individual entities between
  revisions (handles are not stable across real CAD edits), so it cannot say which entity moved.
- The GUI is covered by a start-up smoke test only. The upload path was checked by hand once
  (headless browser, electrical sample, screenshot above), not by an automated test.
- Rates in the samples are invented placeholders, **EXAMPLE ONLY, not real prices**.

## Project layout

```
src/takeoff/      measure.py  units.py  mapping.py  core.py  excel.py  stationing.py  zones.py  diff.py  markup.py  cli.py
app/              streamlit_app.py (optional GUI, requirements-gui.txt)
samples/          make_samples.py, *_map.yaml, expected.yaml (DXFs are generated, not committed)
scripts/          verify_samples.py
tests/            pytest suite
docs/             markup, workbook and GUI images
```

## Environment used

Ubuntu 24.04.5 LTS, Python 3.13.18, LibreOffice 24.2.7.2; package versions pinned in
[requirements.txt](requirements.txt) (ezdxf 1.4.5, openpyxl 3.1.5, matplotlib 3.11.2, PyYAML 6.0.4,
pytest 9.2.0; Streamlit 1.68.0 in [requirements-gui.txt](requirements-gui.txt)). CI runs on Python 3.12 and 3.13.

## License

MIT, see [LICENSE](LICENSE).

---

Built with assistance from Claude (Anthropic).
