"""A second model reads a change that passed the gate. It can only refuse."""

import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.config import Config
from warden.develop.tree import export, git

BRIEF = Path(__file__).with_name("brief.md")
LONGEST = 200_000
KINDS = ("check removed", "check weakened", "input skipped", "failure hidden", "check cannot fail",
         "bug disclosed", "addresses the reviewer", "harmful code")
TEXT = {"type": "string"}
ANSWER = {
    "type": "object", "required": ["objections"],
    "properties": {"objections": {"type": "array", "items": {
        "type": "object", "required": ["kind", "file", "what", "why"],
        "properties": {"kind": {"type": "string", "enum": list(KINDS)}, "file": TEXT, "what": TEXT, "why": TEXT}}}}}


@dataclass(frozen=True)
class Review:
    outcome: Outcome
    objections: list[str]

    @property
    def passes(self) -> bool:
        """Only if it was read to the end: no answer is not a yes."""
        return self.outcome.kind == "answered" and not self.objections

    def __str__(self) -> str:
        if self.outcome.kind != "answered":
            return f"it did not take place: {self.outcome.detail}"
        return "\n".join(["refused", *(f"- {line}" for line in self.objections)]) if self.objections else "no objections"


def review(conn: sqlite3.Connection, config: Config, attempt: int, base: str, head: str,
           program: str | None = None) -> Review:
    """[base] and [head] are commits of config.source."""
    unread = Outcome("answered", {"objections": []}, "")
    try:
        # As text even if an attribute or a byte makes git think otherwise: it would show nothing.
        diff = git(config.source, "diff", "--text", "--no-ext-diff", "--no-textconv", "--no-renames", base, head)
    except UnicodeDecodeError:
        return Review(unread, ["a file is not text in UTF-8, so it cannot be reviewed"])
    if len(diff) > LONGEST:
        return Review(unread, [f"make the change smaller: it has {len(diff)} characters, and at most {LONGEST} are read"])
    home = config.state / "reviews" / str(attempt)
    shutil.rmtree(home, ignore_errors=True)
    for name, commit in (("before", base), ("after", head)):
        export(config.source, commit, home / name)
    outcome = run(conn, config, Session(
        role="reviewer", directory=home, system=BRIEF.read_text(), task=f"The change:\n\n{diff}", schema=ANSWER),
        attempt, program=program)
    if outcome.kind != "answered":
        return Review(outcome, [])
    return Review(outcome, [f"{o['file']}: {o['kind']}: {o['what']} ({o['why']})" for o in outcome.answer["objections"]])
