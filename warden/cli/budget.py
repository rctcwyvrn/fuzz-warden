"""`warden budget`: what the agents may still use today, and a new start for it."""

import sqlite3
import time

from warden.agent.allowance import costs, rests
from warden.agent.budget import COUNTED, full, used
from warden.agent.window import BUDGETS, DAY, begins, reset
from warden.config import Config


def _clock(at: float) -> str:
    return time.strftime("%m-%d %H:%M", time.localtime(at))


def listing(conn: sqlite3.Connection, config: Config, now: float) -> str:
    agent, lines = config.agent, []

    def line(name: str, said: str, budget: str) -> None:
        since = begins(conn, budget, now)
        lines.append(f"{name:10} {said}" + (f"  (reset {_clock(since)})" if since > now - DAY else ""))
    for name, role in (("planner", "planner"), ("workers", "worker")):
        (n, most), seconds = used(conn, agent, role, now), full(conn, agent, role, now)
        line(name, f"{n} of {most} sessions" + (f", the next after {_clock(now + seconds)}" if seconds > 0 else ""), name)
    if agent.summary:
        n = conn.execute(f"select count(*) from sessions where role = 'summarizer' and {COUNTED} and started_at > ?",
                         (begins(conn, "summaries", now),)).fetchone()[0]
        line("summaries", f"{n} of {agent.summary.sessions} sessions", "summaries")
    for name, model in agent.models.items():
        rest = rests(conn, agent, name, now)
        line(name, f"${sum(usd for _, usd in costs(conn, name, now)):.2f}" + (f" of ${model.usd_a_day:g}" if model.usd_a_day else ", no limit")
             + (f", rests until {_clock(now + rest)}" if rest else ""), "dollars")
    spent = conn.execute("select coalesce(sum(cost_usd), 0) from sessions where started_at > ?", (now - DAY,)).fetchone()[0]
    return "\n".join([*lines, f"in all, ${spent:.2f} in the last 24 hours"])


def budget(conn: sqlite3.Connection, config: Config, names: list[str] | None) -> str:
    """[names] are to be reset: none of them if it is None, and all if it is empty."""
    if config.agent is None:
        raise SystemExit("the settings have no [agent]")
    if names is not None:
        if unknown := set(names) - set(BUDGETS):
            raise SystemExit(f"nothing was reset: there is no {', '.join(sorted(unknown))}, only {', '.join(BUDGETS)}")
        reset(conn, tuple(dict.fromkeys(names)) or BUDGETS)
    return listing(conn, config, time.time())
