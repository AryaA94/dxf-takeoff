"""Drawing units: read $INSUNITS and convert to metres."""

from __future__ import annotations

# $INSUNITS code -> (name, metres per drawing unit)
INSUNITS = {
    1: ("inches", 0.0254),
    2: ("feet", 0.3048),
    3: ("miles", 1609.344),
    4: ("millimetres", 0.001),
    5: ("centimetres", 0.01),
    6: ("metres", 1.0),
    7: ("kilometres", 1000.0),
    10: ("yards", 0.9144),
    14: ("decimetres", 0.1),
}

UNIT_ALIASES = {"in": 1, "ft": 2, "mi": 3, "mm": 4, "cm": 5, "m": 6, "km": 7, "yd": 10, "dm": 14}


def scale_to_metres(doc, assume: str | None = None) -> tuple[float, str, list[str]]:
    """Return (metres per drawing unit, unit name, warnings).

    If $INSUNITS is 0 (unset), the drawing could be in anything, so a
    warning is always raised. The `assume` option (e.g. "mm") picks the
    unit; without it the tool assumes metres.
    """
    warnings: list[str] = []
    code = doc.header.get("$INSUNITS", 0)
    if code == 0:
        if assume:
            if assume not in UNIT_ALIASES:
                raise ValueError(f"unknown unit '{assume}', use one of {sorted(UNIT_ALIASES)}")
            code = UNIT_ALIASES[assume]
            warnings.append(f"$INSUNITS is unset; using --assume-units {assume} as instructed.")
        else:
            warnings.append(
                "$INSUNITS is unset (0): drawing units are unknown. Assuming metres. "
                "Check a known dimension and pass --assume-units if this is wrong."
            )
            code = 6
    if code not in INSUNITS:
        raise ValueError(f"unsupported $INSUNITS code {code}")
    name, factor = INSUNITS[code]
    return factor, name, warnings
