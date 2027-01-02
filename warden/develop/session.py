"""A session with a workspace and a bench, for every agent that looks at one package."""

import shutil
import sqlite3
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.build.attempt import attempt as build
from warden.campaign.stop import stop
from warden.campaign.unit import query
from warden.config import Config
from warden.develop.workspace import Workspace, prepare

TEXT = {"type": "string"}
TOOLS = ("build", "fuzz", "replay", "unreached", "planted", "restore")
# From wherever the session starts it, and not from a directory of the agent's.
SERVER = (f"import sys; sys.path.insert(0, {str(Path(__file__).parents[2])!r});"
          " from warden.develop.server import main; main()")


def listed(**fields: dict) -> dict:
    return {"type": "array", "items": {"type": "object", "properties": fields, "required": list(fields)}}


def sweep(prefix: str) -> None:
    """Stops what the session's tools have left."""
    for line in query("list-units", "--all", "--plain", "--no-legend", f"{prefix}-*.service").splitlines():
        stop(line.split()[0], prefix)


def at_bench(conn: sqlite3.Connection, config: Config, settings: Path, *, role: str, package: str, attempt: int,
             base: str, brief: Path, task: Callable[[Workspace], str], schema: dict, writes: bool,
             saved: Sequence[Path] = (), files: str | None = None, keep: Callable[[Workspace], object] = lambda _: None,
             program: str | None = None) -> tuple[Outcome, Workspace | None]:
    """[settings] is the file that [config] was read from. The session starts with the files of the commit [files], if they
    are not to be those of [base]. [keep] sees what a model without an answer has left, before it is gone. Needs to be `apart`."""
    home, prefix = config.state / "attempts" / str(attempt), f"{config.unit_prefix}-attempt{attempt}"
    built = build(config.source, base, package, config.state / "attempts" / "roots" / str(attempt))
    if built.path is None:
        return Outcome("failed", None, f"the harness does not build:\n{built.log}"), None

    def start() -> Workspace:
        sweep(prefix)
        space = prepare(home, config.source, files or base, built.path)
        space.saved.mkdir()
        for path in saved:
            shutil.copyfile(path, space.saved / path.name)
        return space

    def reset() -> None:
        keep(space)
        start()

    space = start()
    session = Session(
        role=role, directory=space.repository, also=(space.library,), writes=writes, system=brief.read_text(),
        task=task(space), schema=schema, tools=TOOLS, reset=reset,
        server=(sys.executable, "-P", "-c", SERVER, str(settings.resolve()), str(home), package, base, prefix))
    try:
        outcome = run(conn, config, session, attempt, program=program)
        if outcome.kind != "answered":
            keep(space)
        return outcome, space
    finally:
        sweep(prefix)
        shutil.rmtree(space.campaigns, ignore_errors=True)
