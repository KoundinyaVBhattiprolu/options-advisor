"""Contract finder: rank contracts by liquidity and fit (DESIGN.md §3.3).

Spread matters most: it is what you lose the moment you enter.
Always suggests a limit price at the mid.
"""

from __future__ import annotations


def _band(value: float, good: float, warn: float, lower_is_better: bool = True):
    """Return 'good' / 'warn' / 'avoid' for one check."""
    if lower_is_better:
        if value < good:
            return "good"
        if value < warn:
            return "warn"
        return "avoid"
    if value > good:
        return "good"
    if value > warn:
        return "warn"
    return "avoid"


def score_contract(c: dict, dte_range=(60, 120), delta_range=(0.40, 0.60)) -> dict:
    spread = c["spread_pct"]
    spread_band = _band(spread, 0.05, 0.10)
    oi_band = _band(c["open_interest"], 1000, 100, lower_is_better=False)
    vol_band = _band(c["volume"], 100, 10, lower_is_better=False)
    delta_band = "good" if delta_range[0] <= abs(c["delta"]) <= delta_range[1] else (
        "warn" if 0.25 <= abs(c["delta"]) < delta_range[0] else "avoid")
    dte_band = "good" if dte_range[0] <= c["dte"] <= dte_range[1] else (
        "warn" if 30 <= c["dte"] < dte_range[0] else "avoid")
    points = {"good": 2, "warn": 1, "avoid": 0}
    # Spread counts double: it is what you lose the moment you enter.
    score = (points[spread_band] * 2 + points[oi_band] + points[vol_band]
             + points[delta_band] + points[dte_band])
    return {
        **c,
        "spread_band": spread_band, "oi_band": oi_band, "vol_band": vol_band,
        "delta_band": delta_band, "dte_band": dte_band, "score": score,
        "limit_price": c["mid"],
        "limit_note": (f"Limit at the mid ${c['mid']:.2f}. Nudge $0.05–$0.20 "
                       f"at a time if it does not fill."),
    }


def rank_chain(chain: list[dict], kind: str | None = None,
               dte_range=(60, 120), delta_range=(0.40, 0.60)) -> list[dict]:
    scored = [score_contract(c, dte_range, delta_range) for c in chain]
    if kind:
        scored = [c for c in scored if c["kind"] == kind]
    scored.sort(key=lambda c: (-c["score"], c["spread_pct"]))
    return scored
