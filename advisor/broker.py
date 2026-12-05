"""Broker layer.

Two modes, one interface (read-only — Stage 1 never places orders):

* ``sample`` — bundled made-up data. Works with no credentials. Default.
* ``robinhood`` — the official Robinhood REST API only
  (https://api.robinhood.com), Bearer token from .env. No scraping, no
  unofficial libraries, no unofficial endpoints. Read-only calls only:
  positions, orders, quotes. No credentials exist yet, so this path is a
  scaffold: it raises BrokerError with setup guidance when no token is set.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod

import requests

from . import sample_data
from .config import advisor_mode

ROBINHOOD_API = "https://api.robinhood.com"


class BrokerError(RuntimeError):
    pass


class Broker(ABC):
    """Read-only broker interface. Stage 1 never places orders."""

    @abstractmethod
    def get_positions(self) -> list[dict]:
        """Open option positions, freshly fetched."""

    @abstractmethod
    def get_orders(self) -> list[dict]:
        """Recent option orders/fills, freshly fetched."""

    @abstractmethod
    def get_quote(self, symbol: str) -> dict:
        """Underlying quote: price, day change, IV context."""

    @abstractmethod
    def get_chain(self, symbol: str) -> list[dict]:
        """Option chain for the underlying."""

    def place_order(self, *args, **kwargs):  # noqa: D102
        raise BrokerError(
            "Stage 1 is read-only. This advisor never places orders."
        )


class SampleBroker(Broker):
    """Made-up data for demo use. Clearly labelled SAMPLE everywhere."""

    mode = "sample"

    def get_positions(self) -> list[dict]:
        return [dict(p) for p in sample_data.POSITIONS]

    def get_orders(self) -> list[dict]:
        return [dict(f) for f in sample_data.FILLS]

    def get_quote(self, symbol: str) -> dict:
        quote = sample_data.QUOTES.get(symbol.upper())
        if quote is None:
            raise BrokerError(f"No sample quote for {symbol!r}. Try XYZ, ABC or QRS.")
        return {"symbol": symbol.upper(), **dict(quote)}

    def get_chain(self, symbol: str) -> list[dict]:
        chain = sample_data.CHAINS.get(symbol.upper())
        if chain is None:
            raise BrokerError(f"No sample chain for {symbol!r}. Try XYZ, ABC or QRS.")
        return [dict(c) for c in chain]


class RobinhoodBroker(Broker):
    """Official Robinhood REST API, read-only, token from .env.

    Setup: create an API token in Robinhood's official developer access and
    put it in .env as ROBINHOOD_API_TOKEN. No token is stored in code.
    """

    mode = "robinhood"

    def __init__(self, token: str | None = None):
        self.token = token or os.environ.get("ROBINHOOD_API_TOKEN", "")
        if not self.token:
            raise BrokerError(
                "Robinhood mode needs ROBINHOOD_API_TOKEN in .env. "
                "Get a token from Robinhood's official developer access, "
                "then set ADVISOR_MODE=robinhood. Until then, sample mode is used."
            )
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        })

    def _get(self, path: str, params: dict | None = None) -> dict:
        resp = self.session.get(f"{ROBINHOOD_API}{path}", params=params or {}, timeout=15)
        if resp.status_code == 401:
            raise BrokerError("Robinhood token rejected (401). Check ROBINHOOD_API_TOKEN.")
        resp.raise_for_status()
        return resp.json()

    def get_positions(self) -> list[dict]:
        data = self._get("/options/positions/", {"nonzero": "true"})
        return data.get("results", [])

    def get_orders(self) -> list[dict]:
        data = self._get("/options/orders/", {"ordering": "-updated_at"})
        return data.get("results", [])

    def get_quote(self, symbol: str) -> dict:
        data = self._get("/quotes/", {"symbols": symbol.upper()})
        results = data.get("results", [])
        if not results:
            raise BrokerError(f"No Robinhood quote for {symbol!r}.")
        q = results[0]
        return {
            "symbol": symbol.upper(),
            "price": float(q.get("last_trade_price") or 0),
            "day_change_pct": 0.0,
        }

    def get_chain(self, symbol: str) -> list[dict]:
        # Official options chain endpoint; full field mapping is done when
        # live credentials exist. Kept minimal and read-only on purpose.
        data = self._get("/options/chains/", {"equity_instrument__symbol": symbol.upper()})
        return data.get("results", [])


def get_broker() -> Broker:
    """Broker for the configured mode. Falls back to sample with a warning."""
    mode = advisor_mode()
    if mode == "robinhood":
        try:
            return RobinhoodBroker()
        except BrokerError as exc:
            print(f"Warning: {exc}\nFalling back to SAMPLE mode.")
            return SampleBroker()
    return SampleBroker()
