"""CLI: `python advisor.py <command>` — Stage 1, read-only.

Commands (DESIGN.md §6): explain, whatif, find, review, positions, pnl,
house-money, journal, review-week, learn. Fresh data is fetched from the
broker on every run; nothing is reasoned from cached holdings.
"""

from __future__ import annotations

import argparse
import re
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .broker import get_broker
from .config import load_local, load_rules
from .explain import explain_contract, explain_term
from .find import rank_chain
from .journal import weekly_review
from .learn import DISCIPLINE_RULES, mark_done, next_lesson, quiz_from_journal
from .pnl import cashflow_pnl, house_money_summary, pnl_by_account
from .positions import checkup, exposure
from .pricing import whatif
from .review import consequence_card
from .store import add_journal, all_deposits, all_fills, all_journal, get_db

console = Console()
SAMPLE_NOTE = "[dim]SAMPLE DATA — made-up tickers and numbers for demo only[/dim]"


def parse_contract(text: str):
    """Parse 'XYZ 110 call', 'XYZ Jun 110 call', 'XYZ 90 put'.

    Returns (symbol, strike, kind) or None if it looks like a glossary term.
    """
    tokens = re.findall(r"[A-Za-z]+|\d+(?:\.\d+)?", text)
    kind = None
    strike = None
    symbol = None
    for tok in tokens:
        low = tok.lower()
        if low in ("call", "calls"):
            kind = "call"
        elif low in ("put", "puts"):
            kind = "put"
        elif re.fullmatch(r"\d+(?:\.\d+)?", tok):
            strike = float(tok)
        elif symbol is None and re.fullmatch(r"[A-Za-z]{1,5}", tok):
            symbol = tok.upper()
    if symbol and strike is not None and kind:
        return symbol, strike, kind
    return None


def find_contract(broker, symbol: str, strike: float, kind: str):
    chain = broker.get_chain(symbol)
    same = [c for c in chain if c["kind"] == kind and c["strike"] == strike]
    if same:
        return min(same, key=lambda c: c["dte"])
    near = [c for c in chain if c["kind"] == kind]
    if near:
        return min(near, key=lambda c: abs(c["strike"] - strike))
    return None


def display_account(nickname: str, local: dict) -> str:
    """Show the nickname plus masked last-4. Nicknames are labels, not secrets;
    only real account numbers get masked."""
    for acct in local.get("accounts", []):
        if acct.get("nickname") == nickname:
            last4 = acct.get("account_last4", "")
            return f"{nickname} ••{last4}" if last4 else nickname
    return nickname


def cmd_explain(args, broker, rules, local):
    parsed = parse_contract(args.query)
    if parsed is None:
        console.print(Panel(explain_term(args.query), title="Glossary"))
        return
    symbol, strike, kind = parsed
    contract = find_contract(broker, symbol, strike, kind)
    if contract is None:
        console.print(f"[red]No {kind} ${strike:g} contract found for {symbol}.[/red]")
        return
    quote = broker.get_quote(symbol)
    text = explain_contract(contract, quote["price"],
                            earnings_in_days=quote.get("earnings_in_days"),
                            iv_30d_avg=quote.get("iv_30d_avg"))
    console.print(Panel(text, title=f"Explain: {symbol} ${strike:g} {kind}"))
    console.print(SAMPLE_NOTE)


def cmd_whatif(args, broker, rules, local):
    parsed = parse_contract(args.contract)
    if parsed is None:
        console.print("[red]Give a contract like: XYZ 110 call[/red]")
        return
    symbol, strike, kind = parsed
    contract = find_contract(broker, symbol, strike, kind)
    if contract is None:
        console.print(f"[red]No {kind} ${strike:g} contract found for {symbol}.[/red]")
        return
    quote = broker.get_quote(symbol)
    move = float(args.move)
    days = int(args.days)
    result = whatif(contract, quote["price"], move, days)
    table = Table(title=f"What if {symbol} moves {move:+.0f}% and {days} days pass?")
    table.add_column("Stock", justify="right")
    table.add_column("Days left", justify="right")
    table.add_column("Est. value", justify="right")
    table.add_column("Change", justify="right")
    table.add_row(f"${result['new_spot']:.2f}", str(result["remaining_dte"]),
                  f"${result['est_value']:.2f} (${result['est_value_total']:.0f})",
                  f"${result['change_per_contract']:+.0f} ({result['change_pct']:+.1f}%)")
    console.print(table)
    console.print(f"[dim]{result['note']}[/dim]")
    console.print(SAMPLE_NOTE)


def cmd_find(args, broker, rules, local):
    chain = broker.get_chain(args.ticker)
    lo, hi = (int(x) for x in args.days.split("-"))
    ranked = rank_chain(chain, kind=args.kind,
                        dte_range=(lo, hi),
                        delta_range=tuple(rules["contract"]["delta_range"]))
    table = Table(title=f"Ranked {args.ticker} {args.kind or 'call/put'} contracts "
                        f"({lo}–{hi} DTE)")
    for col in ("Strike", "Exp", "DTE", "Mid", "Spread", "OI", "Vol",
                "Delta", "Score", "Limit"):
        table.add_column(col, justify="right")
    for c in ranked[:8]:
        table.add_row(f"${c['strike']:g}", c["expiration"], str(c["dte"]),
                      f"${c['mid']:.2f}", f"{c['spread_pct'] * 100:.1f}%",
                      f"{c['open_interest']:,}", f"{c['volume']}",
                      f"{c['delta']:.2f}", str(c["score"]), f"${c['limit_price']:.2f}")
    console.print(table)
    if ranked:
        console.print(f"[dim]{ranked[0]['limit_note']}[/dim]")
    console.print(SAMPLE_NOTE)


def cmd_review(args, broker, rules, local):
    parsed = parse_contract(f"{args.symbol} {args.strike} {args.kind}")
    symbol, strike, kind = parsed
    chain = broker.get_chain(symbol)
    contract = find_contract(broker, symbol, strike, kind)
    if contract is None:
        console.print(f"[red]No {kind} ${strike:g} contract found for {symbol}.[/red]")
        return
    if args.price:
        contract = {**contract, "mid": args.price,
                    "bid": args.price - 0.15, "ask": args.price + 0.15}
    quote = broker.get_quote(symbol)
    conn = get_db()
    journal = all_journal(conn)
    bankroll = local.get("play_bankroll", local.get("bankroll", 10000))
    card = consequence_card(contract, quote["price"], args.qty, args.side,
                            bankroll, rules, journal,
                            earnings_in_days=quote.get("earnings_in_days"))
    lines = [
        f"Cost:        ${card['cost']:,.0f} = {card['cost_pct_bankroll']}% of play bankroll "
        f"(rule: max {rules['sizing']['max_pct_per_trade'] * 100:.0f}%)",
        f"Break-even:  {symbol} ${card['breakeven']:.2f} by {contract['expiration']} "
        f"(needs {card['breakeven_move_pct']:+.1f}%)",
        f"Time decay:  about -${card['daily_decay']:.0f}/day if {symbol} goes nowhere",
        f"Worst case:  -${-card['worst_case']:,.0f} (expires worthless)",
        "",
        "In 2 weeks if the stock...",
    ]
    for s in card["scenarios"]:
        label = {  -10: "drops 10%", 0: "stays flat", 5: "rises 5%"}.get(s["move_pct"], "")
        lines.append(f"   {label:>11} → ${s['change_per_contract']:+.0f}")
    lines.append("")
    lines.append("Checks:")
    for status, text in card["checks"]:
        mark = {"bad": "✗", "ok": "✓", "info": "•"}[status]
        lines.append(f"   {mark} {text}")
    lines.append("")
    lines.append(f"Friend says: \"{card['advice']}\"")
    console.print(Panel("\n".join(lines),
                        title=f"Considering: {args.side.upper()} {args.qty} {symbol} "
                              f"${strike:g} {kind} at ${contract['mid']:.2f}"))
    console.print(SAMPLE_NOTE)


def cmd_positions(args, broker, rules, local):
    positions = broker.get_positions()
    quotes = {s: broker.get_quote(s) for s in {p["symbol"] for p in positions}}
    conn = get_db()
    rows = checkup(positions, quotes, rules, all_journal(conn))
    table = Table(title="Position checkup")
    for col in ("Account", "Contract", "Qty", "Cost", "Value", "P&L", "DTE",
                "Decay/day"):
        table.add_column(col, justify="right")
    for r in rows:
        table.add_row(display_account(r["account"], local),
                      f"{r['symbol']} ${r['strike']:g} {r['kind']}",
                      str(r["qty"]), f"${r['cost']:,.0f}", f"${r['value']:,.0f}",
                      f"${r['pnl']:+,.0f} ({r['pnl_pct']:+.1f}%)",
                      str(r["dte"]), f"-${r['daily_decay']:.0f}")
    console.print(table)
    exp = exposure(positions)
    console.print(f"Exposure by ticker: {exp['by_ticker']}")
    console.print(f"Direction: {exp['by_direction']}  "
                  f"Concentration: {exp['concentration_pct']}%")
    for w in exp["warnings"]:
        console.print(f"[yellow]⚠ {w}[/yellow]")
    for r in rows:
        for note in r["notes"]:
            console.print(f"[yellow]• {r['symbol']} ${r['strike']:g} {r['kind']}: {note}[/yellow]")
    console.print(SAMPLE_NOTE)


def cmd_pnl(args, broker, rules, local):
    conn = get_db()
    positions = broker.get_positions()
    fills = all_fills(conn, account=args.account, symbol=args.ticker)
    if args.account or args.ticker:
        row = cashflow_pnl(fills, positions, account=args.account, symbol=args.ticker)
        scope = args.account or args.ticker or "All"
        console.print(Panel(
            f"Spent ${row['spent']:,.2f}   Received ${row['received']:,.2f}   "
            f"Open value ${row['open_value']:,.2f}\n"
            f"Profit: ${row['profit']:+,.2f}   "
            f"Own money at risk: ${row['cash_at_risk']:,.2f}",
            title=f"P&L — {scope}"))
    else:
        table = Table(title="Options P&L — cash-flow method")
        for col in ("Account", "Spent", "Received", "Open value", "Profit"):
            table.add_column(col, justify="right")
        for row in pnl_by_account(fills, positions):
            table.add_row(display_account(row["account"], local), f"${row['spent']:,.0f}",
                          f"${row['received']:,.0f}", f"${row['open_value']:,.0f}",
                          f"${row['profit']:+,.0f}")
        console.print(table)
    console.print(SAMPLE_NOTE)


def cmd_house_money(args, broker, rules, local):
    conn = get_db()
    positions = broker.get_positions()
    summary = house_money_summary(all_fills(conn), positions, all_deposits(conn))
    console.print(Panel(
        f"Profit: ${summary['profit']:+,.2f}   "
        f"Own money at risk: ${summary['cash_at_risk']:,.2f}\n"
        f"{summary['open_summary']}\n"
        f"{summary['status']}",
        title="House money"))
    console.print(SAMPLE_NOTE)


def cmd_journal(args, broker, rules, local):
    conn = get_db()
    if args.journal_cmd == "add":
        entry = {
            "date": args.date, "symbol": args.symbol.upper(), "setup": args.setup,
            "type": args.type, "emotion": args.emotion, "result": args.result,
            "pnl": args.pnl, "lesson": args.lesson or "",
        }
        entry_id = add_journal(conn, entry)
        console.print(f"[green]Journal entry #{entry_id} saved.[/green]")
    else:
        rows = all_journal(conn)
        table = Table(title="Trade journal")
        for col in ("Date", "Symbol", "Setup", "Type", "Emotion", "Result", "P&L"):
            table.add_column(col)
        for r in rows:
            table.add_row(r["date"], r["symbol"], r["setup"], r["type"],
                          r["emotion"], r["result"], f"${r['pnl']:+,.0f}")
        console.print(table)
        for r in rows:
            if r["lesson"]:
                console.print(f"[dim]{r['date']} {r['symbol']}: {r['lesson']}[/dim]")


def cmd_review_week(args, broker, rules, local):
    conn = get_db()
    review = weekly_review(all_journal(conn), all_fills(conn))
    lines = [
        f"Week: {review['week_start']} → {review['week_end']}",
        f"Trades: {review['trades']}   Week P&L: ${review['week_pnl']:+,.2f}",
        f"Win rate: {review['win_rate_pct']}%   "
        f"Avg win ${review['avg_win']:+,.0f} / Avg loss ${review['avg_loss']:+,.0f}",
        f"Rule-following score: {review['rule_following_score_pct']}% "
        f"({review['rule_trades']} rule trades, {review['impulse_trades']} impulse)",
        "",
        f"Lesson for next week: {review['lesson_for_next_week']}",
    ]
    console.print(Panel("\n".join(lines), title="Weekly review"))


def cmd_learn(args, broker, rules, local):
    conn = get_db()
    lesson = next_lesson(conn)
    console.print(Panel(
        f"Level {lesson['level']} — {lesson['name']}\nNext topic: {lesson['topic']}",
        title="Lesson of the day"))
    console.print("[bold]How disciplined traders operate:[/bold]")
    for rule in DISCIPLINE_RULES:
        console.print(f"  • {rule}")
    if args.quiz:
        conn2 = get_db()
        for q in quiz_from_journal(all_journal(conn2)):
            console.print(Panel(f"Q: {q['question']}\nA: {q['answer']}", title="Self-check"))
    if args.done:
        mark_done(conn, args.done)
        console.print(f"[green]Marked done: {args.done}[/green]")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="advisor",
                                description="Options Advisor — Stage 1 (read-only). "
                                            "Education and decision support, not financial advice.")
    sub = p.add_subparsers(dest="command", required=True)

    pe = sub.add_parser("explain", help="Explain a contract or a term, in plain English")
    pe.add_argument("query", nargs="+", help='e.g. "XYZ 110 call" or "delta"')
    pe.set_defaults(func=cmd_explain)

    pw = sub.add_parser("whatif", help="Simulate a price move and time passing")
    pw.add_argument("contract", help='e.g. "XYZ 110 call"')
    pw.add_argument("--move", required=True, help="stock move in %, e.g. -10")
    pw.add_argument("--days", default=14, help="days that pass (default 14)")
    pw.set_defaults(func=cmd_whatif)

    pf = sub.add_parser("find", help="Rank contracts by liquidity and fit")
    pf.add_argument("ticker")
    pf.add_argument("kind", nargs="?", choices=["call", "put"], default=None)
    pf.add_argument("--days", default="60-120", help="DTE range, e.g. 60-120")
    pf.set_defaults(func=cmd_find)

    pr = sub.add_parser("review", help="Consequence card for a trade idea")
    pr.add_argument("side", choices=["buy", "sell"])
    pr.add_argument("qty", type=int)
    pr.add_argument("symbol")
    pr.add_argument("strike", type=float)
    pr.add_argument("kind", choices=["call", "put"])
    pr.add_argument("--price", type=float, default=None, help="limit price per share")
    pr.set_defaults(func=cmd_review)

    pp = sub.add_parser("positions", help="Position checkup + exposure")
    pp.set_defaults(func=cmd_positions)

    pn = sub.add_parser("pnl", help="Cash-flow P&L (received - spent + open value)")
    pn.add_argument("--account", default=None)
    pn.add_argument("--ticker", default=None)
    pn.set_defaults(func=cmd_pnl)

    ph = sub.add_parser("house-money", help="How much of your own money is still at risk")
    ph.set_defaults(func=cmd_house_money)

    pj = sub.add_parser("journal", help="Trade journal")
    pjs = pj.add_subparsers(dest="journal_cmd", required=True)
    pja = pjs.add_parser("add")
    pja.add_argument("--symbol", required=True)
    pja.add_argument("--setup", required=True)
    pja.add_argument("--type", choices=["rule-based", "impulse"], required=True)
    pja.add_argument("--emotion", choices=["calm", "fomo", "fear", "revenge"], required=True)
    pja.add_argument("--result", choices=["win", "loss", "open"], required=True)
    pja.add_argument("--pnl", type=float, default=0.0)
    pja.add_argument("--lesson", default="")
    pja.add_argument("--date", default=None)
    pjs.add_parser("list")
    pj.set_defaults(func=cmd_journal)

    prw = sub.add_parser("review-week", help="Weekly review: P&L, win rate, rule score")
    prw.set_defaults(func=cmd_review_week)

    pl = sub.add_parser("learn", help="Next lesson + self-check quiz")
    pl.add_argument("--quiz", action="store_true")
    pl.add_argument("--done", default=None, help="mark a topic done")
    pl.set_defaults(func=cmd_learn)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "explain":
        args.query = " ".join(args.query)
    if getattr(args, "journal_cmd", None) == "add" and not args.date:
        from .pricing import today
        args.date = today()
    broker = get_broker()
    rules = load_rules()
    local = load_local()
    args.func(args, broker, rules, local)
    return 0


if __name__ == "__main__":
    sys.exit(main())
