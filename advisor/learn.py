"""Learning path (DESIGN.md §4): levels, topics, and a self-check quiz.

Lessons are tracked in SQLite (lessons table). The quiz is built from the
trades actually logged, not from generic questions.
"""

from __future__ import annotations

LEVELS = [
    {"level": 1, "name": "Basics",
     "topics": ["Calls vs puts", "Strike", "Expiration", "Premium",
                "1 contract = 100 shares", "Buying vs selling",
                "Why selling usually beats exercising"]},
    {"level": 2, "name": "Pricing",
     "topics": ["Intrinsic vs extrinsic value", "Time decay", "Delta", "IV",
                "IV crush around earnings", "Break-even"]},
    {"level": 3, "name": "Choosing contracts",
     "topics": ["Liquidity (spread, OI, volume)", "Picking strike and expiration",
                "Limit orders at the mid"]},
    {"level": 4, "name": "Managing trades",
     "topics": ["Position sizing", "Profit targets", "Stop losses", "Time stops", "Rolling"]},
    {"level": 5, "name": "Strategies",
     "topics": ["Debit spreads (bull call, bear put)", "Covered calls",
                "Protective puts", "When each fits"]},
    {"level": 6, "name": "Psychology",
     "topics": ["Chasing", "FOMO", "Revenge trading", "Tilt", "Journaling",
                "Why most day traders lose"]},
    {"level": 7, "name": "Rules and taxes",
     "topics": ["Pattern day trader rule", "Wash sales", "Short-term gains",
                "IRA vs taxable"]},
]

DISCIPLINE_RULES = [
    "Write the plan (entry, exit, stop) before entering.",
    "Risk 1–5% of the bankroll per trade.",
    "Set a max daily or weekly loss, and stop when it is hit.",
    "Journal every trade, including the emotion.",
    "Use a checklist: no trade unless every box is ticked.",
    "No setup, no trade. Most days are 'do nothing' days.",
]


def next_lesson(conn) -> dict:
    done = {r["topic"] for r in conn.execute(
        "SELECT topic FROM lessons WHERE done = 1").fetchall()}
    for level in LEVELS:
        for topic in level["topics"]:
            if topic not in done:
                return {"level": level["level"], "name": level["name"], "topic": topic}
    return {"level": 7, "name": "Rules and taxes",
            "topic": "All levels complete — review your journal and start again at Level 1."}


def mark_done(conn, topic: str) -> None:
    level = next((lv["level"] for lv in LEVELS if topic in lv["topics"]), 0)
    conn.execute("INSERT OR IGNORE INTO lessons (level, topic, done) VALUES (?,?,1)",
                 (level, topic))
    conn.execute("UPDATE lessons SET done = 1 WHERE topic = ?", (topic,))
    conn.commit()


def quiz_from_journal(journal: list[dict]) -> list[dict]:
    """Self-check questions built from the trades actually logged."""
    questions = []
    for j in journal:
        if j["type"] == "impulse":
            questions.append({
                "question": (f"Your {j['symbol']} trade ({j['setup']}) was logged as "
                             f"impulse with emotion {j['emotion']} and lost "
                             f"${abs(j['pnl']):,.0f}. What should happen next time?"),
                "answer": "Wait for a written plan and a checklist. No setup, no trade.",
            })
        elif j["result"] == "win":
            questions.append({
                "question": (f"Your {j['symbol']} trade ({j['setup']}) won "
                             f"${j['pnl']:,.0f}. What rule helped?"),
                "answer": j["lesson"],
            })
    if not questions:
        questions.append({
            "question": "One contract covers how many shares?",
            "answer": "100 shares. A $4.20 premium means $420 per contract.",
        })
    return questions
