"""Sample data mode. Everything here is MADE UP for demo purposes.

All tickers (XYZ, ABC, QRS) and numbers are fictional, per the design doc.
Sample mode works with no broker credentials and is the default.
Nothing here is a real position, fill, or quote.
"""

from __future__ import annotations

from datetime import date, timedelta

SAMPLE_LABEL = "SAMPLE DATA — made-up tickers and numbers for demo only"

TODAY = date.today()


def _exp(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


# Underlying quotes: symbol -> {price, day_change_pct, iv_30d_avg, earnings_in_days}
QUOTES = {
    "XYZ": {"price": 100.00, "day_change_pct": 0.012, "iv_30d_avg": 0.48,
            "earnings_in_days": 21, "day_high_20d": 108.00, "ma_200d": 92.00},
    "ABC": {"price": 52.40, "day_change_pct": -0.018, "iv_30d_avg": 0.35,
            "earnings_in_days": 45, "day_high_20d": 58.00, "ma_200d": 47.50},
    "QRS": {"price": 210.75, "day_change_pct": 0.041, "iv_30d_avg": 0.62,
            "earnings_in_days": 8, "day_high_20d": 214.00, "ma_200d": 185.00},
}


def _contract(symbol, kind, strike, dte, bid, ask, oi, volume, delta, theta,
              iv, day_change_pct=0.0):
    mid = (bid + ask) / 2
    return {
        "symbol": symbol,
        "kind": kind,  # "call" or "put"
        "strike": strike,
        "expiration": _exp(dte),
        "dte": dte,
        "bid": bid,
        "ask": ask,
        "mid": round(mid, 2),
        "open_interest": oi,
        "volume": volume,
        "delta": delta,
        "theta": theta,
        "iv": iv,
        "day_change_pct": day_change_pct,
        "spread_pct": round((ask - bid) / mid, 4) if mid else 0.0,
    }


# Option chains, keyed by underlying symbol.
CHAINS = {
    "XYZ": [
        # Design-doc example: XYZ Jun $110 call at $4.20, delta 0.35.
        _contract("XYZ", "call", 110, 75, 4.05, 4.35, 4100, 620, 0.35, -0.05, 0.55, 0.06),
        _contract("XYZ", "call", 100, 75, 6.90, 7.20, 8200, 1450, 0.55, -0.06, 0.52, 0.03),
        _contract("XYZ", "call", 95, 75, 9.80, 10.20, 3900, 480, 0.68, -0.05, 0.50, 0.02),
        _contract("XYZ", "call", 120, 45, 1.45, 1.70, 900, 95, 0.18, -0.04, 0.58, 0.42),
        _contract("XYZ", "put", 90, 75, 6.20, 6.60, 4100, 540, -0.32, -0.04, 0.54, 0.42),
        _contract("XYZ", "put", 95, 75, 8.10, 8.50, 2300, 310, -0.45, -0.05, 0.53, 0.10),
        _contract("XYZ", "put", 85, 105, 4.40, 4.75, 1500, 120, -0.25, -0.03, 0.50, 0.01),
    ],
    "ABC": [
        _contract("ABC", "call", 55, 90, 2.10, 2.30, 2600, 410, 0.42, -0.03, 0.38, -0.02),
        _contract("ABC", "call", 50, 90, 4.60, 4.85, 5100, 890, 0.62, -0.03, 0.36, 0.01),
        _contract("ABC", "put", 50, 90, 2.40, 2.65, 1800, 210, -0.38, -0.03, 0.37, 0.05),
        _contract("ABC", "put", 45, 60, 1.10, 1.30, 700, 60, -0.20, -0.02, 0.39, 0.00),
    ],
    "QRS": [
        _contract("QRS", "call", 220, 80, 8.90, 9.40, 3200, 760, 0.44, -0.09, 0.64, 0.08),
        _contract("QRS", "call", 200, 80, 15.20, 15.80, 5400, 1100, 0.66, -0.10, 0.61, 0.04),
        _contract("QRS", "put", 200, 80, 9.60, 10.10, 2900, 430, -0.40, -0.08, 0.63, 0.12),
    ],
}

# Open positions (long options). "cost" is the premium paid per contract.
POSITIONS = [
    {
        "id": "pos-1", "account": "Brokerage", "symbol": "XYZ", "kind": "call",
        "strike": 100, "expiration": _exp(75), "dte": 75, "qty": 1,
        "cost": 6.50, "mark": 7.05, "delta": 0.55, "theta": -0.06,
        "opened": (TODAY - timedelta(days=12)).isoformat(),
    },
    {
        "id": "pos-2", "account": "Brokerage", "symbol": "XYZ", "kind": "put",
        "strike": 90, "expiration": _exp(75), "dte": 75, "qty": 1,
        "cost": 5.80, "mark": 6.40, "delta": -0.32, "theta": -0.04,
        "opened": (TODAY - timedelta(days=20)).isoformat(),
    },
    {
        "id": "pos-3", "account": "IRA", "symbol": "ABC", "kind": "call",
        "strike": 55, "expiration": _exp(90), "dte": 90, "qty": 2,
        "cost": 1.95, "mark": 2.20, "delta": 0.42, "theta": -0.03,
        "opened": (TODAY - timedelta(days=5)).isoformat(),
    },
]

# Fills ledger (options only). amount is signed cash flow: buys negative, sells positive.
FILLS = [
    {"account": "Brokerage", "date": (TODAY - timedelta(days=12)).isoformat(),
     "symbol": "XYZ", "kind": "call", "strike": 100, "expiration": _exp(75),
     "side": "buy", "qty": 1, "price": 6.50, "amount": -650.00, "order_id": "S-1001"},
    {"account": "Brokerage", "date": (TODAY - timedelta(days=20)).isoformat(),
     "symbol": "XYZ", "kind": "put", "strike": 90, "expiration": _exp(75),
     "side": "buy", "qty": 1, "price": 5.80, "amount": -580.00, "order_id": "S-1002"},
    {"account": "IRA", "date": (TODAY - timedelta(days=5)).isoformat(),
     "symbol": "ABC", "kind": "call", "strike": 55, "expiration": _exp(90),
     "side": "buy", "qty": 2, "price": 1.95, "amount": -390.00, "order_id": "S-1003"},
    # Closed trades (realised history for the P&L / review-week math).
    {"account": "Brokerage", "date": (TODAY - timedelta(days=40)).isoformat(),
     "symbol": "XYZ", "kind": "call", "strike": 95, "expiration": _exp(-10),
     "side": "buy", "qty": 1, "price": 4.20, "amount": -420.00, "order_id": "S-0901"},
    {"account": "Brokerage", "date": (TODAY - timedelta(days=25)).isoformat(),
     "symbol": "XYZ", "kind": "call", "strike": 95, "expiration": _exp(-10),
     "side": "sell", "qty": 1, "price": 6.30, "amount": 630.00, "order_id": "S-0902"},
    {"account": "Brokerage", "date": (TODAY - timedelta(days=30)).isoformat(),
     "symbol": "ABC", "kind": "put", "strike": 50, "expiration": _exp(-5),
     "side": "buy", "qty": 1, "price": 2.00, "amount": -200.00, "order_id": "S-0903"},
    {"account": "Brokerage", "date": (TODAY - timedelta(days=18)).isoformat(),
     "symbol": "ABC", "kind": "put", "strike": 50, "expiration": _exp(-5),
     "side": "sell", "qty": 1, "price": 1.10, "amount": 110.00, "order_id": "S-0904"},
    {"account": "IRA", "date": (TODAY - timedelta(days=60)).isoformat(),
     "symbol": "QRS", "kind": "call", "strike": 200, "expiration": _exp(-30),
     "side": "buy", "qty": 1, "price": 9.00, "amount": -900.00, "order_id": "S-0905"},
    {"account": "IRA", "date": (TODAY - timedelta(days=45)).isoformat(),
     "symbol": "QRS", "kind": "call", "strike": 200, "expiration": _exp(-30),
     "side": "sell", "qty": 1, "price": 13.50, "amount": 1350.00, "order_id": "S-0906"},
]

DEPOSITS = [
    {"account": "Brokerage", "date": (TODAY - timedelta(days=90)).isoformat(), "amount": 2000.00},
    {"account": "IRA", "date": (TODAY - timedelta(days=90)).isoformat(), "amount": 3000.00},
]

JOURNAL_SEED = [
    {"date": (TODAY - timedelta(days=25)).isoformat(), "symbol": "XYZ",
     "setup": "Dip call after pullback", "type": "rule-based", "emotion": "calm",
     "result": "win", "pnl": 210.00,
     "lesson": "Waited for the first green close; sizing stayed inside the 5% rule."},
    {"date": (TODAY - timedelta(days=18)).isoformat(), "symbol": "ABC",
     "setup": "Bought a put after a big down move", "type": "impulse", "emotion": "fomo",
     "result": "loss", "pnl": -90.00,
     "lesson": "Chased after the move; the put was already up. Wait for a bounce day."},
    {"date": (TODAY - timedelta(days=45)).isoformat(), "symbol": "QRS",
     "setup": "Rip put faded too early", "type": "rule-based", "emotion": "calm",
     "result": "win", "pnl": 450.00,
     "lesson": "Sold half at +50% as planned; let the rest ride to +100%."},
]
