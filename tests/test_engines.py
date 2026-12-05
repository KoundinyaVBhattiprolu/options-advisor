"""Tests for the Options Advisor engines (Stage 1, sample data)."""

import math

from advisor import sample_data
from advisor.broker import SampleBroker
from advisor.explain import explain_contract, explain_term
from advisor.find import rank_chain
from advisor.pnl import cashflow_pnl
from advisor.pricing import (black_scholes, breakeven, intrinsic_value,
                             sell_vs_exercise, whatif)
from advisor.review import consequence_card
from advisor.store import all_fills, all_journal, connect, seed_if_empty
from advisor.config import load_rules, mask_account


def test_mask_account():
    assert mask_account("123456789") == "••••6789"
    assert mask_account("1234") == "••1234"


def test_intrinsic_and_breakeven():
    assert intrinsic_value("call", 100, 90) == 10.0
    assert intrinsic_value("put", 100, 110) == 10.0
    assert intrinsic_value("call", 100, 110) == 0.0
    assert breakeven("call", 110, 4.20) == 114.20
    assert breakeven("put", 90, 6.40) == 83.60


def test_black_scholes_sane():
    # At-the-money call with 75 DTE should be worth more than intrinsic (0).
    v = black_scholes("call", 100, 100, 75 / 365, 0.05, 0.5)
    assert 0 < v < 20
    # Deep in-the-money put is worth about strike - spot.
    v2 = black_scholes("put", 100, 150, 75 / 365, 0.05, 0.5)
    assert 45 < v2 < 52


def test_whatif_direction():
    broker = SampleBroker()
    contract = broker.get_chain("XYZ")[0]  # XYZ 110 call
    down = whatif(contract, 100.0, -10, 14)
    up = whatif(contract, 100.0, 10, 14)
    assert down["est_value"] < contract["mid"]
    assert up["est_value"] > contract["mid"]


def test_sell_keeps_time_value():
    sv = sell_vs_exercise("call", 100, 110, 4.20)
    assert sv["sell_value"] == 420.0
    assert sv["exercise_value"] == 0.0
    assert sv["time_value_kept_by_selling"] == 420.0


def test_cashflow_pnl_sample():
    broker = SampleBroker()
    conn = connect(":memory:")
    seed_if_empty(conn)
    fills = all_fills(conn)
    positions = broker.get_positions()
    total = cashflow_pnl(fills, positions)
    # Spent: 650+580+390+420+200+900 = 3140. Received: 630+110+1350 = 2090.
    assert total["spent"] == 3140.0
    assert total["received"] == 2090.0
    # Open value: 7.05*100 + 6.40*100 + 2.20*100*2 = 705+640+440 = 1785.
    assert total["open_value"] == 1785.0
    assert total["profit"] == 2090 + 1785 - 3140
    assert total["cash_at_risk"] == 1050.0
    assert total["house_money"] is False


def test_find_ranks_spread_first():
    broker = SampleBroker()
    ranked = rank_chain(broker.get_chain("XYZ"), kind="call")
    assert ranked[0]["score"] >= ranked[-1]["score"]
    # Best-ranked call should have a tight spread.
    assert ranked[0]["spread_pct"] < 0.10


def test_consequence_card_flags_oversize():
    broker = SampleBroker()
    contract = broker.get_chain("XYZ")[4]  # XYZ 90 put, mid 6.40
    rules = load_rules()
    card = consequence_card(contract, 100.0, 1, "buy", 10000, rules, [])
    assert card["cost"] == 640.0
    assert card["breakeven"] == 83.60
    assert any("Size" in text for _, text in card["checks"])
    # 640 > 5% of 10000 (500) so size check must be bad.
    assert any(s == "bad" and "Size" in t for s, t in card["checks"])


def test_explain_uses_real_numbers():
    broker = SampleBroker()
    contract = broker.get_chain("XYZ")[0]
    text = explain_contract(contract, 100.0, earnings_in_days=21, iv_30d_avg=0.48)
    assert "$4.20" in text and "$110" in text and "$114.20" in text
    assert "Delta 0.35" in text


def test_glossary():
    assert "Delta" in explain_term("delta")
    assert "100 shares" in explain_term("call")


def test_sample_broker_fresh_data():
    broker = SampleBroker()
    assert len(broker.get_positions()) == 3
    assert broker.get_quote("XYZ")["price"] == 100.00
    assert len(broker.get_chain("XYZ")) == 7


def test_place_order_refused():
    broker = SampleBroker()
    try:
        broker.place_order()
    except RuntimeError as exc:
        assert "read-only" in str(exc)
    else:
        raise AssertionError("place_order must refuse in Stage 1")
