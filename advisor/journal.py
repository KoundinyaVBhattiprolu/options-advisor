"""Trade journal and weekly review (DESIGN.md §3.7).

Each entry logs setup, rule-based vs impulse, emotion, result, lesson.
Weekly review: P&L, win rate, average win vs average loss, rule-following
score, rule trades vs impulse trades, and one lesson for next week.
"""

from __future__ import annotations

from datetime import date, timedelta

from .pricing import today


def weekly_review(journal: list[dict], fills: list[dict]) -> dict:
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    recent = [j for j in journal if j["date"] >= week_ago]
    wins = [j for j in recent if j["result"] == "win"]
    losses = [j for j in recent if j["result"] == "loss"]
    decided = wins + losses
    win_rate = len(wins) / len(decided) * 100 if decided else 0.0
    avg_win = (sum(j["pnl"] for j in wins) / len(wins)) if wins else 0.0
    avg_loss = (sum(j["pnl"] for j in losses) / len(losses)) if losses else 0.0
    rule_trades = [j for j in recent if j["type"] == "rule-based"]
    impulse_trades = [j for j in recent if j["type"] == "impulse"]
    rule_score = len(rule_trades) / len(recent) * 100 if recent else 100.0
    week_pnl = sum(j["pnl"] for j in recent)
    lesson = ""
    if impulse_trades and sum(j["pnl"] for j in impulse_trades) < 0:
        lesson = "Impulse trades lost money this week. Next week: no trade without a written plan."
    elif rule_score < 100 and recent:
        lesson = "Some trades broke the rules. Next week: checklist before every trade."
    elif decided:
        lesson = "Discipline held. Keep sizing inside the 5% rule and selling half at +50%."
    else:
        lesson = "No trades logged this week. No setup, no trade — most days are do-nothing days."
    return {
        "week_start": week_ago,
        "week_end": today(),
        "trades": len(recent),
        "week_pnl": round(week_pnl, 2),
        "win_rate_pct": round(win_rate, 1),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "rule_following_score_pct": round(rule_score, 1),
        "rule_trades": len(rule_trades),
        "impulse_trades": len(impulse_trades),
        "lesson_for_next_week": lesson,
    }
