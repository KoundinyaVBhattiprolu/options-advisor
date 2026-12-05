# Options Advisor — Stage 1 (read-only)

A personal options advisor that teaches while it helps: it explains every
trade in plain English, shows the consequences before you decide, and keeps
you disciplined. Full spec: `DESIGN.md` in `~/workspace/user/files/`.

**Stage 1 never places orders.** It is education and decision support, not
financial advice. All example tickers and numbers are made up.

## What it does (Stage 1)

| Command | What you get |
|---|---|
| `advisor explain "XYZ 110 call"` | Plain-English explanation with the real numbers |
| `advisor explain delta` | Glossary on demand |
| `advisor whatif "XYZ 110 call" --move -10 --days 14` | Estimated value if the stock moves and time passes |
| `advisor find XYZ call --days 60-120` | Contracts ranked by liquidity (spread, OI, volume, delta, DTE) |
| `advisor review buy 1 XYZ 90 put --price 6.40` | Consequence card: cost, break-even, worst case, scenarios, rule checks |
| `advisor positions` | Position checkup + exposure + exit-rule status |
| `advisor pnl` | Cash-flow P&L: `received − spent + open value` |
| `advisor house-money` | How much of your own money is still at risk |
| `advisor journal add/list` | Trade journal (setup, rule/impulse, emotion, lesson) |
| `advisor review-week` | Weekly review: win rate, rule-following score, lesson |
| `advisor learn [--quiz]` | Next lesson + self-check quiz from your own trades |

A web UI (same engines) shows the positions checkup, P&L summary, and an
explain box — so the app can be hosted and shared as a link.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# CLI (sample data — works with no credentials)
python advisor.py explain "XYZ 110 call"
python advisor.py positions
python advisor.py pnl

# Web UI
uvicorn advisor.web:app --reload
# open http://127.0.0.1:8000
```

## Data modes

- **sample (default):** bundled made-up data (tickers XYZ, ABC, QRS). Works
  with no credentials. Every screen says SAMPLE.
- **robinhood:** official Robinhood REST API only, read-only, token from
  `.env` (`ROBINHOOD_API_TOKEN`). No scraping, no unofficial libraries or
  endpoints. Set `ADVISOR_MODE=robinhood` in `.env`. No credentials exist
  yet — sample mode is what works out of the box.

## Config

- `rules.yaml` — shareable rules (sizing, exits, liquidity, coach).
- `config.local.yaml` — your account nicknames (last 4 digits only) and
  bankroll. Copy from `config.local.yaml.example`. **Gitignored.**
- `.env` — secrets only. Copy from `.env.example`. **Gitignored.**

Account numbers are masked to the last 4 digits everywhere.

## Deploy (Render free tier)

`render.yaml` is included: push the repo, create a Blueprint from it, and
Render builds (`pip install -r requirements.txt`) and starts
(`uvicorn advisor.web:app --host 0.0.0.0 --port $PORT`) the web UI.

Note: on the free tier the SQLite file is ephemeral, so the journal resets
on redeploy. Fine for the demo; add a persistent disk or external DB if the
journal must survive deploys.

## Tests

```bash
pytest -q
```

## Roadmap

- Stage 2: paper trading with the strategy module (DESIGN.md §7).
- Stage 3: daily scan, alerts, approval-based orders in one dedicated account.
