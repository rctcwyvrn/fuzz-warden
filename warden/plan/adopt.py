"""Makes jobs of what the planner has chosen."""

import sqlite3

from warden.config import Config
from warden.develop.session import TEXT
from warden.work import ideas, jobs

MOST = 3
JOBS = {"type": "array", "items": {
    "type": "object", "required": ["kind", "package", "subject", "goal", "evidence", "idea"],
    "properties": {"kind": {"type": "string", "enum": ["harness", "explore"]}, "package": TEXT, "subject": TEXT,
                   "goal": TEXT, "evidence": TEXT, "idea": {"type": "integer"}}}}


def adopt(conn: sqlite3.Connection, config: Config, chosen: list[dict], requested: bool = False) -> tuple[list[int], list[tuple[str, str]]]:
    """The numbers of the new jobs, and the subjects of the others with the reasons."""
    added, refused = [], [(job["subject"], f"more than {MOST} at once") for job in chosen[MOST:]]
    open_ideas = {i["id"]: i["package"] for i in ideas.waiting(conn)}
    for job in chosen[:MOST]:
        if job["package"] not in config.packages:
            refused.append((job["subject"], f"there is no package {job['package']}"))
            continue
        number = jobs.add(conn, job["kind"], job["package"], job["subject"], job["goal"], job["evidence"], requested)
        if number is None:
            refused.append((job["subject"], "a job with this subject is open or shelved"))
            continue
        added.append(number)
        if open_ideas.get(job["idea"]) == job["package"]:
            ideas.taken(conn, job["idea"], number)
    return added, refused
