"""python -m warden.summarize.server STATE: serves `query` to a session."""

import os
import sys
from pathlib import Path

from warden.agent.process import die_with_parent
from warden.agent.serve import Tool, serve
from warden.store.schema import TABLES
from warden.summarize.query import ROWS, query

TOOL = ("Runs one select on the store, a SQLite database, and returns at most "
        f"{ROWS} rows. Times are seconds since 1970. The payloads of events are JSON. The tables:\n{TABLES}")


def main() -> None:
    os.umask(0o077)
    die_with_parent()
    state = Path(sys.argv[1])
    answers = os.fdopen(os.dup(1), "w")
    # Whatever prints by mistake must not get between the answers.
    os.dup2(2, 1)
    serve([Tool("query", TOOL, {"sql": {"type": "string"}}, lambda sql: query(state, sql))], sys.stdin, answers)


if __name__ == "__main__":
    main()
