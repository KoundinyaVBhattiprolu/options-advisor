"""Pricing engine: plain-English numbers for one contract.

Uses a Black-Scholes estimate (normal CDF via math.erf) for what-if
simulation only. Intrinsic value, time value, break-even and the Greeks
shown in `explain` come from the contract's own numbers, not the model.
No external pricing dependency.
"""

from __future__ import annotations

import math
from datetime import date

CONTRACT_MULTIPLIER = 100


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def black_scholes(kind: str, spot: float, strike: float, t_years: float,
                  rate: float, iv: float) -> float:
    """Theoretical option value per share. t_years in years, iv as a decimal."""
    if t_years <= 0 or iv <= 0 or spot <= 0:
        return max(0.0, spot - strike) if kind == "call" else max(0.0, strike - spot)
    d1 = (math.log(spot / strike) + (rate + 0.5 * iv * iv) * t_years) / (iv * math.sqrt(t_years))
    d2 = d1 - iv * math.sqrt(t_years)
    if kind == "call":
        return spot * norm_cdf(d1) - strike * math.exp(-rate * t_years) * norm_cdf(d2)
    return strike * math.exp(-rate * t_years) * norm_cdf(-d2) - spot * norm_cdf(-d1)


def intrinsic_value(kind: str, spot: float, strike: float) -> float:
    if kind == "call":
        return max(0.0, spot - strike)
    return max(0.0, strike - spot)


def time_value(premium: float, kind: str, spot: float, strike: float) -> float:
    return max(0.0, premium - intrinsic_value(kind, spot, strike))


def breakeven(kind: str, strike: float, premium: float) -> float:
    return strike + premium if kind == "call" else strike - premium


def breakeven_move_pct(kind: str, strike: float, premium: float, spot: float) -> float:
    be = breakeven(kind, strike, premium)
    return (be - spot) / spot * 100 if spot else 0.0


def delta_estimate(kind: str, spot: float, strike: float, t_years: float,
                   rate: float, iv: float) -> float:
    if t_years <= 0 or iv <= 0:
        return 1.0 if (kind == "call" and spot > strike) else 0.0
    d1 = (math.log(spot / strike) + (rate + 0.5 * iv * iv) * t_years) / (iv * math.sqrt(t_years))
    return norm_cdf(d1) if kind == "call" else norm_cdf(d1) - 1.0


def whatif(contract: dict, spot: float, move_pct: float, days_pass: int,
           rate: float = 0.05) -> dict:
    """Estimate the contract value if the stock moves and time passes.

    Simple and honest about its limits: holds IV flat, uses Black-Scholes.
    """
    new_spot = spot * (1 + move_pct / 100.0)
    remaining_dte = max(0, contract["dte"] - days_pass)
    t_years = remaining_dte / 365.0
    value = black_scholes(contract["kind"], new_spot, contract["strike"],
                          t_years, rate, contract.get("iv", 0.5))
    current = contract["mid"]
    return {
        "new_spot": round(new_spot, 2),
        "remaining_dte": remaining_dte,
        "est_value": round(value, 2),
        "est_value_total": round(value * CONTRACT_MULTIPLIER, 2),
        "change_per_contract": round((value - current) * CONTRACT_MULTIPLIER, 2),
        "change_pct": round((value - current) / current * 100, 1) if current else 0.0,
        "note": "Estimate only: IV held flat, Black-Scholes. Not a quote.",
    }


def scenario_table(contract: dict, spot: float, days: int = 14) -> list[dict]:
    """Value in N days if the stock drops 10%, stays flat, or rises 5%."""
    rows = []
    for move in (-10, 0, 5):
        rows.append({"move_pct": move, **whatif(contract, spot, move, days)})
    return rows


def sell_vs_exercise(kind: str, spot: float, strike: float, premium: float,
                     qty: int = 1) -> dict:
    """Selling keeps the time value; exercising throws it away."""
    intrinsic = intrinsic_value(kind, spot, strike)
    tv = time_value(premium, kind, spot, strike)
    return {
        "sell_value": round(premium * CONTRACT_MULTIPLIER * qty, 2),
        "exercise_value": round(intrinsic * CONTRACT_MULTIPLIER * qty, 2),
        "time_value_kept_by_selling": round(tv * CONTRACT_MULTIPLIER * qty, 2),
        "advice": ("Selling keeps the time value. Exercising early throws it away "
                   "unless you need the shares."),
    }


def today() -> str:
    return date.today().isoformat()
