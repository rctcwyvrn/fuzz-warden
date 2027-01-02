"""Runs one headless session, and keeps what it did."""

import ctypes
import json
import os
import signal
import sqlite3
import subprocess
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from warden.agent.command import command
from warden.agent.opencode_run import run as run_opencode
from warden.agent.order import left, order, takes_over
from warden.agent.outcome import Outcome, outcome
from warden.config import Config
from warden.store.events import record

KEPT = ("HOME", "PATH", "USER", "LANG", "XDG_RUNTIME_DIR", "NIX_PATH", "NIX_SSL_CERT_FILE", "SSL_CERT_FILE")
LIBC = ctypes.CDLL(None)
PR_SET_PDEATHSIG = 1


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


def die_with_parent() -> None:
    LIBC.prctl(PR_SET_PDEATHSIG, signal.SIGKILL)


def _claude(config: Config, session: Session, log: Path, minutes: float, program: str) -> Outcome:
    result = Outcome("failed", None, "warden stopped it")
    try:
        with tempfile.TemporaryDirectory(dir=log.parent) as scratch:
            system, servers = Path(scratch) / "system", Path(scratch) / "servers"
            system.write_text(session.system)
            served = {"warden": {"command": session.server[0], "args": list(session.server[1:])}} if session.server else {}
            servers.write_text(json.dumps({"mcpServers": served}))
            args = command(config.agent, system=system, servers=servers, schema=session.schema,
                           tools=session.tools, writes=session.writes, also=session.also, program=program)
            environment = {k: os.environ[k] for k in KEPT if k in os.environ}
            # Builds and fuzzing take minutes, and the session's own limit still holds.
            environment["MCP_TOOL_TIMEOUT"] = str(int(minutes * 60_000))
            before = log.stat().st_size if log.exists() else 0  # what the other model said
            with log.open("a") as out:
                process = subprocess.Popen(args, cwd=session.directory, env=environment, stdin=subprocess.PIPE,
                                           stdout=out, stderr=subprocess.STDOUT, text=True, start_new_session=True,
                                           preexec_fn=die_with_parent)  # noqa: PLW1509  One thread.
                try:
                    process.communicate(session.task, timeout=minutes * 60)
                    result = outcome(log.read_bytes()[before:].decode(errors="replace"), process.returncode)
                except subprocess.TimeoutExpired:
                    result = Outcome("failed", None, f"not done after {minutes:g} minutes")
                finally:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
    except OSError as error:
        result = Outcome("failed", None, str(error))
    return result


def _in_turn(conn: sqlite3.Connection, config: Config, session: Session, attempt: int | None, number: int, log: Path,
             program: str) -> Outcome:
    """Lets one model try, and then perhaps the other. Returns what came of it, with the cost of both."""
    minutes, tried = config.agent.session_minutes, []
    for by in order(conn, config.agent, session.role, attempt, time.time()):
        if tried and session.reset:
            # The next model is not told what this one did, and would take its half of a change for the harness.
            session.reset()
        record(conn, "model_started", session=number, role=session.role, by=by)
        if by == "claude":
            result = _claude(config, session, log, minutes, program)
        else:
            most = min(config.agent.session_usd, left(conn, config.agent, time.time()))
            limited = replace(config, agent=replace(config.agent, session_usd=most))
            result = run_opencode(limited, session, log, minutes)
        record(conn, "model_ended", session=number, role=session.role, by=by, outcome=result.kind,
               detail=result.detail[:500], cost_usd=result.cost_usd)
        tried.append((by, result))
        if not takes_over(by, session.role, result):
            break
    cost = sum(r.cost_usd for _, r in tried)
    if result.kind == "answered" or len(tried) == 1:
        return replace(result, cost_usd=cost)
    # A limit is not the job's fault, whoever else has failed.
    kind = "limited" if any(r.kind == "limited" for _, r in tried) else "failed"
    return Outcome(kind, None, "; ".join(f"{by}: {r.detail}" for by, r in tried), cost)


def run(conn: sqlite3.Connection, config: Config, session: Session, attempt: int | None = None,
        program: str = "claude") -> Outcome:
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
