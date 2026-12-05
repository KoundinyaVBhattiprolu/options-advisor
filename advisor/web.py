"""Web UI: same engines as the CLI, served over HTTP so the app can be
hosted and shared as a link. Stage 1 is read-only: no order endpoints exist.

Run locally:  uvicorn advisor.web:app --reload
On Render:    uvicorn advisor.web:app --host 0.0.0.0 --port $PORT
"""

from __future__ import annotations

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from . import sample_data
from .broker import get_broker
from .config import load_local, load_rules
from .explain import explain_contract, explain_term
from .find import rank_chain
from .pnl import house_money_summary, pnl_by_account
from .positions import checkup, exposure
from .pricing import whatif
from .store import all_deposits, all_fills, all_journal, get_db
from .cli import find_contract, parse_contract

app = FastAPI(title="Options Advisor — Stage 1 (read-only)",
              description="Education and decision support, not financial advice.")

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Options Advisor — Stage 1</title>
<style>
body{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#222}
h1{font-size:1.6rem} h2{font-size:1.2rem;margin-top:2rem}
.sample{background:#fff3cd;border:1px solid #e6c200;padding:.5rem 1rem;border-radius:6px}
table{border-collapse:collapse;width:100%} td,th{border:1px solid #ddd;padding:.4rem .6rem;text-align:right}
td:first-child,th:first-child{text-align:left}
input,button{padding:.4rem .6rem;font-size:1rem} button{cursor:pointer}
pre{background:#f6f6f6;padding:1rem;border-radius:6px;white-space:pre-wrap}
.note{color:#666;font-size:.9rem}
</style></head><body>
<h1>Options Advisor <small>— Stage 1, read-only</small></h1>
<div class="sample">SAMPLE DATA — made-up tickers and numbers for demo only. Education and decision support, not financial advice. This advisor never places orders.</div>
<h2>Positions checkup</h2>
<div id="positions">Loading…</div>
<h2>P&amp;L — cash-flow method</h2>
<div id="pnl">Loading…</div>
<h2>Explain a contract</h2>
<input id="explain-q" size="30" placeholder="e.g. XYZ 110 call or delta">
<button onclick="explain()">Explain</button>
<pre id="explain-out"></pre>
<h2>Find contracts</h2>
<input id="find-t" size="10" placeholder="Ticker (XYZ)">
<button onclick="find()">Find</button>
<pre id="find-out"></pre>
<script>
async function load(){
  const p = await (await fetch('/api/positions')).json();
  let h = '<table><tr><th>Contract</th><th>Qty</th><th>Cost</th><th>Value</th><th>P&amp;L</th><th>DTE</th><th>Notes</th></tr>';
  for (const r of p.rows) h += `<tr><td>${r.symbol} $${r.strike} ${r.kind}</td><td>${r.qty}</td><td>$${r.cost}</td><td>$${r.value}</td><td>$${r.pnl} (${r.pnl_pct}%)</td><td>${r.dte}</td><td>${(r.notes||[]).join('; ')||'—'}</td></tr>`;
  h += '</table><p class="note">Exposure: ' + JSON.stringify(p.exposure.by_ticker) + '</p>';
  for (const w of p.exposure.warnings) h += '<p>⚠ ' + w + '</p>';
  document.getElementById('positions').innerHTML = h;
  const n = await (await fetch('/api/pnl')).json();
  let t = '<table><tr><th>Account</th><th>Spent</th><th>Received</th><th>Open value</th><th>Profit</th></tr>';
  for (const r of n.by_account) t += `<tr><td>${r.account}</td><td>$${r.spent}</td><td>$${r.received}</td><td>$${r.open_value}</td><td>$${r.profit}</td></tr>`;
  t += '</table><p>' + n.house_money.status + '</p>';
  document.getElementById('pnl').innerHTML = t;
}
async function explain(){
  const q = document.getElementById('explain-q').value;
  const r = await (await fetch('/api/explain?q=' + encodeURIComponent(q))).json();
  document.getElementById('explain-out').textContent = r.text;
}
async function find(){
  const t = document.getElementById('find-t').value || 'XYZ';
  const r = await (await fetch('/api/find?ticker=' + encodeURIComponent(t))).json();
  document.getElementById('find-out').textContent = r.text;
}
load();
</script></body></html>
"""


def _ctx():
    broker = get_broker()
    rules = load_rules()
    local = load_local()
    conn = get_db()
    return broker, rules, local, conn


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/api/health")
def health():
    broker, *_ = _ctx()
    return {"status": "ok", "mode": getattr(broker, "mode", "sample"),
            "sample": sample_data.SAMPLE_LABEL}


@app.get("/api/positions")
def api_positions():
    broker, rules, local, conn = _ctx()
    positions = broker.get_positions()
    quotes = {s: broker.get_quote(s) for s in {p["symbol"] for p in positions}}
    rows = checkup(positions, quotes, rules, all_journal(conn))
    return {"rows": rows, "exposure": exposure(positions)}


@app.get("/api/pnl")
def api_pnl():
    broker, rules, local, conn = _ctx()
    fills = all_fills(conn)
    positions = broker.get_positions()
    return {
        "by_account": pnl_by_account(fills, positions),
        "house_money": house_money_summary(fills, positions, all_deposits(conn)),
    }


@app.get("/api/explain")
def api_explain(q: str = Query(..., description='e.g. "XYZ 110 call" or "delta"')):
    broker, rules, local, conn = _ctx()
    parsed = parse_contract(q)
    if parsed is None:
        return {"text": explain_term(q)}
    symbol, strike, kind = parsed
    contract = find_contract(broker, symbol, strike, kind)
    if contract is None:
        return {"text": f"No {kind} ${strike:g} contract found for {symbol}."}
    quote = broker.get_quote(symbol)
    return {"text": explain_contract(contract, quote["price"],
                                     earnings_in_days=quote.get("earnings_in_days"),
                                     iv_30d_avg=quote.get("iv_30d_avg"))}


@app.get("/api/find")
def api_find(ticker: str = "XYZ", kind: str | None = None):
    broker, rules, local, conn = _ctx()
    chain = broker.get_chain(ticker)
    ranked = rank_chain(chain, kind=kind,
                        dte_range=tuple(rules["contract"]["dte_range"]),
                        delta_range=tuple(rules["contract"]["delta_range"]))
    lines = [f"{c['symbol']} ${c['strike']:g} {c['kind']} exp {c['expiration']} "
             f"mid ${c['mid']:.2f} spread {c['spread_pct'] * 100:.1f}% "
             f"OI {c['open_interest']:,} score {c['score']} "
             f"limit ${c['limit_price']:.2f}" for c in ranked[:8]]
    return {"text": "\n".join(lines) or f"No contracts found for {ticker}."}


@app.get("/api/whatif")
def api_whatif(contract: str, move: float = -10.0, days: int = 14):
    broker, rules, local, conn = _ctx()
    parsed = parse_contract(contract)
    if parsed is None:
        return {"error": 'Give a contract like "XYZ 110 call".'}
    symbol, strike, kind = parsed
    c = find_contract(broker, symbol, strike, kind)
    if c is None:
        return {"error": f"No {kind} ${strike:g} contract found for {symbol}."}
    quote = broker.get_quote(symbol)
    return whatif(c, quote["price"], move, days)
