"""Position checkup (DESIGN.md §3.4): value, P&L, days left, daily decay,
status against exit rules, sell vs hold vs exercise, and portfolio exposure.
"""

from __future__ import annotations

from .pricing import CONTRACT_MULTIPLIER, sell_vs_exercise
from .review import coach_check


def checkup(positions: list[dict], quotes: dict, rules: dict,
             journal: list[dict]) -> list[dict]:
    rows = []
    for p in positions:
        cost = p["cost"] * CONTRACT_MULTIPLIER * p["qty"]
        value = p["mark"] * CONTRACT_MULTIPLIER * p["qty"]
        pnl = value - cost
        spot = quotes.get(p["symbol"], {}).get("price", 0)
        sv = sell_vs_exercise(p["kind"], spot, p["strike"], p["mark"], p["qty"])
        rows.append({
            **p,
            "cost": round(cost, 2),
            "value": round(value, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": round(pnl / cost * 100, 1) if cost else 0.0,
            "daily_decay": round(abs(p["theta"]) * CONTRACT_MULTIPLIER * p["qty"], 2),
            "sell_vs_exercise": sv,
            "notes": coach_check(p, rules, journal),
        })
    return rows


def exposure(positions: list[dict]) -> dict:
    """Exposure by ticker, direction, and expiration month."""
    by_ticker: dict[str, float] = {}
    by_direction: dict[str, float] = {"bullish": 0.0, "bearish": 0.0}
    by_month: dict[str, float] = {}
    for p in positions:
        value = p["mark"] * CONTRACT_MULTIPLIER * p["qty"]
        by_ticker[p["symbol"]] = by_ticker.get(p["symbol"], 0.0) + value
        direction = "bullish" if p["kind"] == "call" else "bearish"
        by_direction[direction] += value
        month = p["expiration"][:7]
        by_month[month] = by_month.get(month, 0.0) + value
    total = sum(by_ticker.values()) or 1.0
    concentration = max(by_ticker.values()) / total if by_ticker else 0.0
    warnings = []
    if concentration > 0.5:
        top = max(by_ticker, key=by_ticker.get)
        warnings.append(f"Concentration: {concentration * 100:.0f}% of open value is in "
                        f"{top}. One bad day hits everything. Consider a hedge.")
    if len(positions) > 4:
        warnings.append("More than 4 open positions (rule: max 4).")
    return {
        "by_ticker": {k: round(v, 2) for k, v in by_ticker.items()},
        "by_direction": {k: round(v, 2) for k, v in by_direction.items()},
        "by_month": {k: round(v, 2) for k, v in by_month.items()},
        "concentration_pct": round(concentration * 100, 1),
        "warnings": warnings,
    }
