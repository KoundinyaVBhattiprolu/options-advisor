"""Trade idea review: the consequence card (DESIGN.md §3.2) + behaviour
coach checks (§3.6). Plain English, consequences first, rules over feelings.
"""

from __future__ import annotations

from .pricing import breakeven, breakeven_move_pct, scenario_table


def consequence_card(contract: dict, spot: float, qty: int, side: str,
                     bankroll: float, rules: dict, journal: list[dict],
                     earnings_in_days: int | None = None) -> dict:
    """Build the consequence card for BUY qty of one contract."""
    cost = contract["mid"] * 100 * qty
    max_pct = rules["sizing"]["max_pct_per_trade"]
    max_cost = bankroll * max_pct
    be = breakeven(contract["kind"], contract["strike"], contract["mid"])
    move = breakeven_move_pct(contract["kind"], contract["strike"], contract["mid"], spot)
    decay = abs(contract["theta"]) * 100 * qty
    scenarios = scenario_table(contract, spot, days=14)
    checks = []

    # Chasing: option up > 25% today, or stock moved > 5%.
    chase = rules["chase_guard"]
    if contract.get("day_change_pct", 0) >= chase["option_day_gain_pct"]:
        checks.append(("bad", f"Chasing: this option is up "
                              f"{contract['day_change_pct'] * 100:.0f}% today"))
    # Size vs the rule.
    if cost > max_cost:
        checks.append(("bad", f"Size: ${cost:,.0f} is {cost / max_cost:.1f}x your max "
                              f"per trade (${max_cost:,.0f}, {max_pct * 100:.0f}% of bankroll)"))
    else:
        checks.append(("ok", f"Size OK: ${cost:,.0f} is within the "
                             f"{max_pct * 100:.0f}% per-trade rule"))
    # Liquidity.
    if contract["spread_pct"] <= 0.05 and contract["open_interest"] >= 1000:
        checks.append(("ok", f"Liquidity OK (spread {contract['spread_pct'] * 100:.0f}%, "
                             f"open interest {contract['open_interest']:,})"))
    else:
        checks.append(("bad", f"Liquidity weak (spread {contract['spread_pct'] * 100:.1f}%, "
                              f"open interest {contract['open_interest']:,})"))
    # Earnings / IV crush.
    if earnings_in_days is not None and earnings_in_days <= 10:
        checks.append(("bad", f"Earnings in {earnings_in_days} days — IV crush risk "
                              f"if you hold through it"))
    # History: buying after a big move.
    chased = [j for j in journal if j["type"] == "impulse"]
    if chased:
        wins = sum(1 for j in chased if j["result"] == "win")
        checks.append(("info", f"Your history: bought after a big move "
                               f"{len(chased)} times → {wins} wins, "
                               f"{len(chased) - wins} losses"))
    # Friend's take.
    advice = "Looks inside your rules. Write the plan (entry, exit, stop) before you enter."
    if any(c[0] == "bad" for c in checks):
        advice = ("At least one rule is flagging this. The default is to wait. "
                  "If you still want it, go smaller and write down why.")
    return {
        "contract": contract,
        "side": side,
        "qty": qty,
        "cost": round(cost, 2),
        "cost_pct_bankroll": round(cost / bankroll * 100, 1) if bankroll else 0,
        "breakeven": round(be, 2),
        "breakeven_move_pct": round(move, 1),
        "daily_decay": round(decay, 2),
        "worst_case": round(-cost, 2),
        "scenarios": scenarios,
        "checks": checks,
        "advice": advice,
    }


def coach_check(position: dict, rules: dict, journal: list[dict]) -> list[str]:
    """Behaviour-coach notes for one open position (§3.6)."""
    notes = []
    exits = rules["exits"]
    cost = position["cost"] * 100 * position["qty"]
    value = position["mark"] * 100 * position["qty"]
    pnl_pct = (value - cost) / cost if cost else 0.0
    if pnl_pct >= exits["take_half_at"]:
        notes.append(f"Profit target hit (+{pnl_pct * 100:.0f}%): sell half, "
                     f"let the rest ride to +{exits['take_rest_at'] * 100:.0f}%.")
    if pnl_pct <= exits["stop_loss"]:
        notes.append(f"Stop loss hit ({pnl_pct * 100:.0f}%): the rule says exit. "
                     f"Do not hold and hope.")
    if position["dte"] <= exits["time_stop_dte"]:
        notes.append(f"Time stop: only {position['dte']} days left "
                     f"(rule: exit at {exits['time_stop_dte']} days).")
    if position["dte"] <= 0:
        notes.append("Expired or expiring today — decide now, do not let it drift.")
    losses = [j for j in journal if j["result"] == "loss"]
    if len(losses) >= rules["coach"]["tilt_losses_in_row"]:
        notes.append("Tilt check: 3+ recent losses in the journal. "
                     "Consider a 3-day pause before the next trade.")
    return notes
