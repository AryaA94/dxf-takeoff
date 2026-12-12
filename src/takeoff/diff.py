"""Compare two revisions of a drawing with the same mapping."""

from __future__ import annotations

from dataclasses import dataclass

from .core import Result
from .mapping import Mapping


@dataclass
class Change:
    item: str
    unit: str
    old: float
    new: float

    @property
    def delta(self) -> float:
        return self.new - self.old

    @property
    def percent(self) -> float | None:
        return None if self.old == 0 else 100.0 * self.delta / self.old


def diff_results(old: Result, new: Result, mapping: Mapping, tol: float = 1e-9) -> list[Change]:
    """One Change per mapped item, in mapping order. Changes within tol count as zero."""
    a, b = old.totals(), new.totals()
    out = []
    for item in mapping.items:
        qa, qb = a.get(item.name, 0.0), b.get(item.name, 0.0)
        if abs(qb - qa) <= tol:
            qb = qa
        out.append(Change(item.name, item.unit, qa, qb))
    return out


def format_diff(changes: list[Change], only_changed: bool = False) -> str:
    width = max(len(c.item) for c in changes)
    lines = [f"  {'Item':<{width}}  {'Rev A':>12}  {'Rev B':>12}  {'Change':>12}  {'%':>8}"]
    for c in changes:
        if only_changed and c.delta == 0:
            continue
        pct = "new" if c.percent is None and c.new else ("" if c.percent is None else f"{c.percent:+.1f}%")
        lines.append(f"  {c.item:<{width}}  {c.old:>12,.3f}  {c.new:>12,.3f}  {c.delta:>+12,.3f}  {pct:>8}  {c.unit}")
    return "\n".join(lines)
