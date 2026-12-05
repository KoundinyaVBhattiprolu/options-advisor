"""Tests for the web UI (FastAPI TestClient, sample data)."""

from fastapi.testclient import TestClient

from advisor.web import app

client = TestClient(app)


def test_index_serves():
    r = client.get("/")
    assert r.status_code == 200
    assert "Options Advisor" in r.text
    assert "SAMPLE DATA" in r.text


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["mode"] == "sample"


def test_positions_endpoint():
    r = client.get("/api/positions")
    assert r.status_code == 200
    data = r.json()
    assert len(data["rows"]) == 3
    assert data["rows"][0]["symbol"] == "XYZ"
    assert "by_ticker" in data["exposure"]


def test_pnl_endpoint():
    r = client.get("/api/pnl")
    assert r.status_code == 200
    data = r.json()
    total = [row for row in data["by_account"] if row["account"] == "Total"][0]
    assert total["profit"] == 2090 + 1785 - 3140
    assert data["house_money"]["house_money"] is False


def test_explain_endpoint_contract():
    r = client.get("/api/explain", params={"q": "XYZ 110 call"})
    assert r.status_code == 200
    assert "$114.20" in r.json()["text"]


def test_explain_endpoint_term():
    r = client.get("/api/explain", params={"q": "delta"})
    assert r.status_code == 200
    assert "Delta" in r.json()["text"]


def test_find_endpoint():
    r = client.get("/api/find", params={"ticker": "XYZ"})
    assert r.status_code == 200
    assert "XYZ" in r.json()["text"]


def test_whatif_endpoint():
    r = client.get("/api/whatif", params={"contract": "XYZ 110 call", "move": -10, "days": 14})
    assert r.status_code == 200
    assert r.json()["est_value"] < 4.20
