"""Writes up a bug of a library, for a person who decides whether to send it."""

import re
import shutil
import sqlite3
import sys
from pathlib import Path

from warden.agent.run import Session, run
from warden.config import Config
from warden.develop.session import TEXT
from warden.report.check import Verdict
from warden.report.desk import Desk
from warden.target.manifest import NoManifest, manifest
from warden.work import jobs
from warden.work.came import Came, unanswered

LANGUAGE = "OCaml"
BRIEF = Path(__file__).with_name("brief.md")
SERVER = (f"import sys; sys.path.insert(0, {str(Path(__file__).parents[2])!r});"
          " from warden.report.server import main; main()")
ANSWER = {
    "type": "object", "required": ["outcome", "libraries", "summary"],
    "properties": {"outcome": {"type": "string", "enum": ["shown", "one program cannot show it", "no bug"]},
                   "libraries": {"type": "array", "items": TEXT}, "summary": TEXT}}


def place(config: Config, finding: int) -> Path:
    return config.state / "reports" / str(finding)


def subject(finding: int) -> str:
    return f"finding {finding}"


def can_show(conn: sqlite3.Connection, package: str) -> bool:
    """The brief, the program and the flake of a report are for one language."""
    built = conn.execute("select store_path from builds where package = ? order by built_at desc, id desc limit 1", (package,)).fetchone()
    try:
        return built is None or manifest(Path(built["store_path"])).language == LANGUAGE
    except NoManifest:
        return True  # From before there were others.


def queue(conn: sqlite3.Connection, package: str, finding: int) -> None:
    """Without a report, the finding itself is still there: `warden findings`."""
    if can_show(conn, package):
        jobs.add(conn, "report", package, subject(finding), "Show the bug without the harness, and propose a fix.", "")


def heading(title: str, verdict: Verdict | None) -> str:
    """What was measured. The model writes the rest."""
    lines = [f"# {title}", "", "Checked by fuzz-warden, in nix's sandbox:" if verdict else "**NOT CHECKED**: one program cannot show it."]
    if verdict:
        lines += ["", "- The library as it is: `repro/repro.ml` fails, 3 times out of 3."]
        if verdict.fixed:
            lines += ["- With `fix.patch`: it passes, 3 times out of 3.", f"- The library's own tests: {verdict.tests}."]
        else:
            lines.append("- There is no fix" + (": one was tried, and did not hold." if verdict.wrong else "."))
        lines += ["", "`nix run` shows the bug" + (", and `nix run .#fixed` shows it gone." if verdict.fixed else ".")]
    return "\n".join([*lines, "", "Nobody has been told. What follows was written by a model.", "", ""])


def keep(config: Config, finding: sqlite3.Row, desk: Desk, verdict: Verdict | None) -> Path:
    """In place of an earlier report."""
    kept = place(config, finding["id"])
    shutil.rmtree(kept, ignore_errors=True)
    kept.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if verdict:
        if not verdict.fixed:
            (desk.report / "fix.patch").unlink(missing_ok=True)
        shutil.copytree(desk.report, kept)
    else:
        kept.mkdir()
    (kept / "README.md").write_text(heading(finding["title"], verdict) + (desk.files / "README.md").read_text())
    return kept


def report(conn: sqlite3.Connection, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str,
           program: str | None = None) -> Came:
    del settings
    found = re.fullmatch(r"finding (\d+)", job["subject"])
    finding = conn.execute("select * from findings where id = ?", (int(found[1]),)).fetchone()
    desk = Desk(config.source, base, config.state / "attempts" / str(attempt))

    def start() -> None:
        shutil.rmtree(desk.home, ignore_errors=True)
        desk.files.mkdir(parents=True)

    start()
    parts = [f"Package of the harnesses: {finding['package']}", f"# {finding['title']}", finding["text"]]
    if failures := jobs.history(conn, job["id"]):
        parts.append("# Tried before\n\n" + "\n\n".join(f["reason"] for f in failures))
    outcome = run(conn, config, Session(
        role="reporter", directory=desk.files, writes=True, system=BRIEF.read_text(), task="\n\n".join(parts), schema=ANSWER,
        tools=("source", "check"), reset=start, server=(sys.executable, "-P", "-c", SERVER, str(config.source), base, str(desk.home))),
        attempt, program=program)
    if came := unanswered(outcome):
        return came
    answer = outcome.answer
    if answer["outcome"] == "no bug":
        return Came("succeeded", f"no report, as the reporter thinks that finding {finding['id']} is no bug: {answer['summary']}")
    if not (desk.files / "README.md").is_file() or (desk.files / "README.md").is_symlink():
        return Came("failed", "there is no README.md")
    if answer["outcome"] != "shown":
        return Came("succeeded", f"{keep(config, finding, desk, None)}, not checked: {answer['summary']}")
    try:
        verdict = desk.verdict(answer["libraries"])
    except ValueError as error:
        return Came("failed", f"{answer['summary']}\n\n{error}")
    if not verdict.shown:
        return Came("failed", f"{answer['summary']}\n\n{verdict}")
    return Came("succeeded", f"{keep(config, finding, desk, verdict)}: {answer['summary']}\n\n{verdict}")
