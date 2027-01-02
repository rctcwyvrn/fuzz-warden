"""python -m warden.develop.server CONFIG WORKSPACE PACKAGE BASE PREFIX: serves a Bench to a session."""

import dataclasses
import os
import sys
from pathlib import Path

from warden.agent.apart import with_its_cores
from warden.agent.process import die_with_parent
from warden.agent.serve import serve
from warden.config import load
from warden.develop.bench import Bench, tools
from warden.develop.workspace import Workspace


def main() -> None:
    os.umask(0o077)
    die_with_parent()
    config, workspace, package, base, prefix = sys.argv[1:]
    settings = dataclasses.replace(with_its_cores(load(Path(config))), unit_prefix=prefix)
    answers = os.fdopen(os.dup(1), "w")
    # Whatever prints by mistake must not get between the answers.
    os.dup2(2, 1)
    serve(tools(Bench(settings, Workspace(Path(workspace)), package, base)), sys.stdin, answers)


if __name__ == "__main__":
    main()
