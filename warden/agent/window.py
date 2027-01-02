"""From when sessions and dollars count against the limits of a day."""

import sqlite3
import time
from collections.abc import Sequence

from warden.store.events import record

DAY = 24 * 3600
BUDGETS = ("planner", "workers", "summaries", "dollars")


def begins(conn: sqlite3.Connection, budget: str, now: float) -> float:
    """A day ago, or when somebody reset it since."""
    last = conn.execute("select max(at) at from budget_resets where budget = ?", (budget,)).fetchone()["at"]
    return max(now - DAY, last or 0)


def reset(conn: sqlite3.Connection, budgets: Sequence[str]) -> None:
    now = time.time()
    conn.executemany("insert into budget_resets (at, budget) values (?, ?)", [(now, budget) for budget in budgets])
    record(conn, "budget_reset", budgets=list(budgets))
