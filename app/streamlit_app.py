"""Optional web GUI.  Run:  streamlit run app/streamlit_app.py"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

# make the package importable when the repo is not pip-installed (e.g. Streamlit Community Cloud)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import ezdxf
import streamlit as st
import yaml

from takeoff.core import run_takeoff
from takeoff.excel import write_workbook
from takeoff.mapping import parse_mapping
from takeoff.markup import draw_markup
from takeoff.zones import filter_zone, parse_polygon, parse_rect

st.set_page_config(page_title="DXF take-off", layout="wide")
st.title("DXF quantity take-off")
st.caption("Upload a DXF drawing and a mapping file. Quantities are in metres, square metres or each.")

dxf_file = st.file_uploader("Drawing (.dxf)", type=["dxf"])
map_file = st.file_uploader("Mapping (.yaml)", type=["yaml", "yml"])
with st.sidebar:
    st.header("Options")
    include_hidden = st.checkbox("Include frozen and off layers")
    assume = st.selectbox("Units if $INSUNITS is unset", ["(not set: warn, assume m)", "m", "mm", "cm", "ft", "in"])
    assume = None if assume.startswith("(") else assume
    zone_kind = st.radio("Zone filter", ["None", "Rectangle", "Polygon"])
    zone_text = ""
    if zone_kind == "Rectangle":
        zone_text = st.text_input("x1,y1,x2,y2 (m)", "")
    elif zone_kind == "Polygon":
        zone_text = st.text_input("x,y;x,y;x,y (m)", "")

if dxf_file and map_file:
    try:
        with tempfile.TemporaryDirectory() as d:
            dxf_path = Path(d) / "drawing.dxf"
            dxf_path.write_bytes(dxf_file.getvalue())
            mapping = parse_mapping(yaml.safe_load(map_file.getvalue()))
            result = run_takeoff(ezdxf.readfile(dxf_path), mapping, include_hidden=include_hidden, assume_units=assume)
            if zone_text.strip():
                zone = parse_rect(zone_text) if zone_kind == "Rectangle" else parse_polygon(zone_text)
                result = filter_zone(result, zone)
            for w in result.warnings:
                st.warning(w)
            totals = result.totals()
            st.subheader(f"Summary (drawing units: {result.unit_name})")
            st.table([{"Item": i.name, "Quantity": round(totals.get(i.name, 0.0), 3), "Unit": i.unit,
                       "Waste": f"{i.waste:.0%}", "Gross": round(totals.get(i.name, 0.0) * (1 + i.waste), 3)}
                      for i in mapping.items])
            png = draw_markup(result, mapping, Path(d) / "markup.png", title=dxf_file.name)
            st.image(png.read_bytes(), caption="Markup (grey = not taken off)")
            xlsx = write_workbook(result, mapping, Path(d) / "takeoff.xlsx", drawing=dxf_file.name)
            st.download_button("Download Excel report", xlsx.read_bytes(), file_name="takeoff.xlsx")
    except Exception as exc:  # show the message instead of a stack trace
        st.error(f"Could not run the take-off: {exc}")
else:
    st.info("Waiting for both files. Sample drawings: python samples/make_samples.py")
