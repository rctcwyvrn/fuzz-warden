"""python -m warden.report.server REPOSITORY BASE HOME: serves a Desk to a session."""

import os
import sys
from pathlib import Path

from warden.agent.process import die_with_parent
from warden.agent.serve import serve
from warden.report.desk import Desk, tools


def main() -> None:
    os.umask(0o077)
    die_with_parent()
    repository, base, home = sys.argv[1:]
    answers = os.fdopen(os.dup(1), "w")
    # Whatever prints by mistake must not get between the answers.
    os.dup2(2, 1)
    serve(tools(Desk(Path(repository), base, Path(home))), sys.stdin, answers)


if __name__ == "__main__":
    main()
