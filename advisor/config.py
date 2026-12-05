"""Config: rules.yaml (shareable) + config.local.yaml (gitignored, personal).

Secrets live in .env (gitignored). Account numbers are always masked to the
last 4 digits before display, logging, or summarising.
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_RULES = {
    "display": {"mask_accounts": True, "default_scope": "options"},
    "liquidity": {"max_spread_pct": 0.10, "min_open_interest": 500, "min_volume": 10},
    "contract": {"dte_range": [60, 120], "delta_range": [0.40, 0.60]},
    "chase_guard": {
        "option_day_gain_pct": 0.25,
        "underlying_day_move_pct": 0.05,
        "iv_vs_30d_avg": 1.3,
    },
    "order_guard": {"sell_below_mark_pct": 0.30, "confirm_extended_hours": True},
    "sizing": {
        "max_pct_per_trade": 0.05,
        "max_open_positions": 4,
        "max_per_ticker": 2,
        "max_one_direction_pct": 0.60,
    },
    "exits": {
        "take_half_at": 0.50,
        "take_rest_at": 1.00,
        "stop_loss": -0.40,
        "time_stop_dte": 30,
    },
    "coach": {
        "revenge_cooloff_hours": 24,
        "tilt_losses_in_row": 3,
        "quiet_hours": ["22:00", "08:00"],
    },
}

DEFAULT_LOCAL = {
    "accounts": [
        {"nickname": "Brokerage", "account_last4": "1234"},
        {"nickname": "IRA", "account_last4": "5678"},
    ],
    "bankroll": 10000,
    "play_bankroll": 10000,
}


def load_yaml(path: Path, default: dict) -> dict:
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        merged = dict(default)
        merged.update(data)
        return merged
    return dict(default)


def load_rules() -> dict:
    return load_yaml(PROJECT_ROOT / "rules.yaml", DEFAULT_RULES)


def load_local() -> dict:
    return load_yaml(PROJECT_ROOT / "config.local.yaml", DEFAULT_LOCAL)


def mask_account(account_number: str) -> str:
    """Mask an account number to its last 4 digits. Never show more."""
    digits = "".join(ch for ch in str(account_number) if ch.isdigit())
    if len(digits) <= 4:
        return f"••{digits}" if digits else "••••"
    return f"••••{digits[-4:]}"


def load_env() -> None:
    """Load .env (gitignored) into os.environ if present. No secrets logged."""
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def advisor_mode() -> str:
    """'sample' (default, works with no credentials) or 'robinhood'."""
    load_env()
    mode = os.environ.get("ADVISOR_MODE", "sample").strip().lower()
    return mode if mode in {"sample", "robinhood"} else "sample"
