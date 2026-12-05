"""Cash-flow P&L (DESIGN.md §3.5) and house money.

    spent        = sum of buy fills
    received     = sum of sell fills
    open_value   = sum of mark x 100 x qty for open positions
    profit       = received + open_value - spent
    cash_at_risk = max(0, spent - received)
"""

from __future__ import annotations

from .pricing import CONTRACT_MULTIPLIER


def cashflow_pnl(fills: list[dict], positions: list[dict],
                 account: str | None = None, symbol: str | None = None) -> dict:
    spent = 0.0
    received = 0.0
    for f in fills:
        if account and f["account"] != account:
            continue
        if symbol and f["symbol"] != symbol.upper():
            continue
        if f["side"] == "buy":
            spent += abs(f["amount"])
        else:
            received += abs(f["amount"])
    open_value = 0.0
    for p in positions:
        if account and p["account"] != account:
            continue
        if symbol and p["symbol"] != symbol.upper():
            continue
        open_value += p["mark"] * CONTRACT_MULTIPLIER * p["qty"]
    profit = received + open_value - spent
    return {
        "spent": round(spent, 2),
        "received": round(received, 2),
        "open_value": round(open_value, 2),
        "profit": round(profit, 2),
        "cash_at_risk": round(max(0.0, spent - received), 2),
        "house_money": spent - received <= 0,
    }


def pnl_by_account(fills: list[dict], positions: list[dict]) -> list[dict]:
    accounts = sorted({f["account"] for f in fills} | {p["account"] for p in positions})
    rows = []
    for acct in accounts:
        row = cashflow_pnl(fills, positions, account=acct)
        row["account"] = acct
        rows.append(row)
    total = cashflow_pnl(fills, positions)
    total["account"] = "Total"
    rows.append(total)
    return rows


def house_money_summary(fills: list[dict], positions: list[dict],
                         deposits: list[dict]) -> dict:
    total = cashflow_pnl(fills, positions)
    deposited = sum(d["amount"] for d in deposits)
    open_contracts = sum(p["qty"] for p in positions)
    calls = sum(p["qty"] for p in positions if p["kind"] == "call")
    puts = sum(p["qty"] for p in positions if p["kind"] == "put")
    open_calls = calls
    open_puts = puts
    def _n(n: int, singular: str) -> str:
        return f"{n} {singular}" if n == 1 else f"{n} {singular}s"
    if total["house_money"]:
        status = "House money: your deposit is back; everything left is profit."
    else:
        status = (f"Own money still at risk: ${total['cash_at_risk']:,.2f}. "
                  f"Sell that much and let the rest ride.")
    return {
        **total,
        "deposited": round(deposited, 2),
        "open_contracts": open_contracts,
        "open_calls": calls,
        "open_puts": puts,
        "open_summary": f"Open: {_n(calls, 'call')}, {_n(puts, 'put')}",
        "status": status,
    }
