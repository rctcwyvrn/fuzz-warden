"""Runs one headless session, and keeps what it did."""

import sqlite3
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from warden.agent import claude_run, opencode_run
from warden.agent.allowance import left
from warden.agent.clock import rule
from warden.agent.order import order
from warden.agent.outcome import Outcome
from warden.config import Config
from warden.store.events import record

# Each takes (model, session, log, minutes, usd) and returns an Outcome. The names are model.KINDS.
RUNNERS = {"claude-code": claude_run.run, "opencode": opencode_run.run}


@dataclass(frozen=True)
class Session:
    role: str
    directory: Path  # with [also], all that its file tools can reach
    system: str
    task: str
    schema: dict
    tools: Sequence[str] = ()
    server: Sequence[str] = ()  # the command that serves the tools
    writes: bool = False
    also: Sequence[Path] = ()  # other directories for the file tools
    reset: Callable[[], object] | None = None  # puts all that the session can change back to how it was


def _in_turn(conn: sqlite3.Connection, config: Config, session: Session, attempt: int | None, number: int, log: Path,
             program: str | None) -> Outcome:
    """Lets one model try, and the fallback if it gives no answer. Returns what came of it, with the cost of both."""
    agent, tried = config.agent, []
    session = replace(session, task=f"{session.task}\n\n{rule(agent.session_minutes, bool(session.server))}")
    for name in order(conn, agent, session.role, attempt, time.time()):
        model = agent.models[name]
        if program and model.kind == "claude-code":
            model = replace(model, program=program)
        if tried and session.reset:
            # The next model is not told what this one did, and would take its half of a change for the harness.
            session.reset()
        record(conn, "model_started", session=number, role=session.role, by=name)
        most = min(agent.session_usd, left(conn, agent, name, time.time()))
        result = RUNNERS[model.kind](model, session, log, agent.session_minutes, most)
        record(conn, "model_ended", session=number, role=session.role, by=name, outcome=result.kind,
               detail=result.detail[:500], cost_usd=result.cost_usd)
        tried.append((name, result))
        if result.kind == "answered":
            break
    if not tried:
        return Outcome("limited", None, f"all models of the {session.role} rest")
    cost = sum(r.cost_usd for _, r in tried)
    if result.kind == "answered" or len(tried) == 1:
        return replace(result, cost_usd=cost)
    # A limit is not the job's fault, whoever else has failed.
    kind = "limited" if any(r.kind == "limited" for _, r in tried) else "failed"
    return Outcome(kind, None, "; ".join(f"{name}: {r.detail}" for name, r in tried), cost)


def run(conn: sqlite3.Connection, config: Config, session: Session, attempt: int | None = None,
        program: str | None = None) -> Outcome:
    """[program] stands in for Claude Code in tests."""
    number = conn.execute("insert into sessions (attempt_id, role, started_at) values (?, ?, ?)",
                          (attempt, session.role, time.time())).lastrowid
    record(conn, "session_started", session=number, role=session.role, attempt=attempt)
    logs = config.state / "sessions"
    logs.mkdir(parents=True, exist_ok=True, mode=0o700)
    log = logs / f"{number}-{session.role}.jsonl"
    result = Outcome("failed", None, "warden stopped it")
    try:
        result = _in_turn(conn, config, session, attempt, number, log, program)
    except OSError as error:
        result = Outcome("failed", None, str(error))
    finally:
        conn.execute("update sessions set ended_at = ?, outcome = ?, detail = ?, cost_usd = ? where id = ?",
                     (time.time(), result.kind, result.detail, result.cost_usd, number))
        record(conn, "session_ended", session=number, outcome=result.kind, detail=result.detail)
    return result
