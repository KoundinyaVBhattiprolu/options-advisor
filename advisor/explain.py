"""Explain mode: plain-English answers using the contract's real numbers,
plus a glossary on demand (DESIGN.md §3.1).
"""

from __future__ import annotations

from .pricing import (breakeven, breakeven_move_pct, intrinsic_value,
                      sell_vs_exercise, time_value)

GLOSSARY = {
    "strike": ("The price at which the option lets you buy (call) or sell (put) "
               "100 shares. It is fixed when the contract is created."),
    "premium": ("What you pay for one option contract, quoted per share. "
                "One contract covers 100 shares, so $4.20 means $420."),
    "intrinsic value": ("What the option is worth right now if you exercised it "
                        "today: for a call, stock price minus strike (or zero)."),
    "extrinsic value": ("The rest of the premium: time value. It is what you "
                        "lose as expiration approaches, and what selling keeps."),
    "delta": ("How much the option moves when the stock moves $1. "
              "Delta 0.35 means about +$0.35 per +$1 in the stock."),
    "theta": ("Daily time decay. Theta -0.05 means the option loses about "
              "$5 a day (per contract) if the stock goes nowhere."),
    "vega": ("How much the option moves when implied volatility moves 1 point. "
             "High vega means the option is very sensitive to IV changes."),
    "iv": ("Implied volatility: how expensive the option is versus its history. "
           "High IV means pricier options, often before earnings."),
    "open interest": ("How many contracts are open. More open interest usually "
                      "means easier to buy and sell at a fair price."),
    "spread": ("Ask minus bid. It is what you lose the moment you enter. "
               "A 3% spread on a $4 contract costs about $0.12 a share."),
    "assignment": ("When the option seller is forced to buy or sell the shares "
                   "because the buyer exercised. Mostly a risk for short options."),
    "call": ("The right to BUY 100 shares at the strike price before expiration. "
             "You buy a call when you expect the stock to rise."),
    "put": ("The right to SELL 100 shares at the strike price before expiration. "
            "You buy a put when you expect the stock to fall, or as protection."),
    "expiration": ("The last day the option can be used. After that it is worth "
                   "whatever its intrinsic value is, usually zero."),
    "break-even": ("The stock price at expiration where the trade makes exactly "
                   "zero: strike plus premium for a call, strike minus premium for a put."),
    "wash sale": ("If you sell at a loss and buy the same (or nearly the same) "
                  "option within 30 days, the loss is deferred for tax. Check all accounts."),
}


def explain_term(term: str) -> str:
    key = term.strip().lower()
    for name, text in GLOSSARY.items():
        if key in name or name in key:
            return f"{name.title()}: {text}"
    known = ", ".join(sorted(GLOSSARY))
    return (f"I don't have a plain-English note for {term!r} yet. "
            f"Try one of: {known}.")


def explain_contract(contract: dict, spot: float, earnings_in_days: int | None = None,
                     iv_30d_avg: float | None = None) -> str:
    """Plain-English explanation of one contract, using its real numbers."""
    kind = contract["kind"]
    strike = contract["strike"]
    premium = contract["mid"]
    verb = "buy" if kind == "call" else "sell"
    direction = "above" if kind == "call" else "below"
    be = breakeven(kind, strike, premium)
    move = breakeven_move_pct(kind, strike, premium, spot)
    intrinsic = intrinsic_value(kind, spot, strike)
    tv = time_value(premium, kind, spot, strike)
    lines = [
        f"You'd pay ${premium:.2f} (${premium * 100:.0f}) for the right to {verb} "
        f"100 {contract['symbol']} shares at ${strike:.2f} until {contract['expiration']}.",
        f"{contract['symbol']} is ${spot:.2f} now, so it needs to be {direction} "
        f"${be:.2f} at expiration for you to profit ({move:+.1f}%).",
        f"Intrinsic value: ${intrinsic:.2f}. Time value: ${tv:.2f} — that is what "
        f"melts away as expiration approaches.",
        f"• Delta {contract['delta']:.2f} → if {contract['symbol']} moves +$1, "
        f"this option moves about +${abs(contract['delta']):.2f}",
        f"• Theta {contract['theta']:.2f} → loses about "
        f"${abs(contract['theta']) * 100:.0f}/day if {contract['symbol']} goes nowhere",
        f"• IV {contract['iv'] * 100:.0f}% → options are "
        + ("pricier than usual" if iv_30d_avg and contract['iv'] > iv_30d_avg * 1.2
           else "around their usual level"),
    ]
    if earnings_in_days is not None and earnings_in_days <= 30:
        lines.append(f"• Earnings in {earnings_in_days} days — IV usually drops "
                     f"after earnings (IV crush), which hurts long options.")
    lines.append(f"• Spread {contract['spread_pct'] * 100:.1f}% "
                 f"(bid ${contract['bid']:.2f} / ask ${contract['ask']:.2f}), "
                 f"open interest {contract['open_interest']:,}.")
    sv = sell_vs_exercise(kind, spot, strike, premium)
    lines.append(f"Sell value ${sv['sell_value']:.0f} vs exercise value "
                 f"${sv['exercise_value']:.0f} — selling keeps "
                 f"${sv['time_value_kept_by_selling']:.0f} of time value.")
    return "\n".join(lines)
