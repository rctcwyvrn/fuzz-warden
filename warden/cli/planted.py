"""Shows that the checks of the harnesses can fail, with a planted bug for each."""

import queue
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from warden.build.build import commit_of
from warden.config import Config
from warden.planted.bug import Bug, bugs
from warden.planted.build import build_all
from warden.planted.hunt import Outcome, hunt, one_target
from warden.planted.seeds import seeds
from warden.store.lock import only_daemon

SEED_SECONDS = 60


def planted(config: Config, names: list[str], revision: str, seconds: float) -> bool:
    """Prints a line for each bug, and returns whether all are noticed."""
    with only_daemon(config.state) as alone:
        if not alone:
            raise SystemExit("a daemon uses this state directory")
        commit = commit_of(config.source, revision)
        found = [b for b in bugs(config.source, commit, list(config.packages))
                 if not names or b.package in names or f"{b.package}/{b.name}" in names]
        if unknown := set(names) - {b.package for b in found} - {f"{b.package}/{b.name}" for b in found}:
            raise SystemExit(f"no planted bugs: {', '.join(sorted(unknown))}")
        if not found:
            raise SystemExit("no planted bugs")
        built = build_all(config, commit, found)
        cores = queue.SimpleQueue()
        for cpu in config.cores:
            cores.put(cpu)

        def prepare(package: str, key: str) -> Path:
            cpu = cores.get()
            try:
                clean = built[package]
                return seeds(config, package, one_target(package, clean, key), clean, cpu, SEED_SECONDS)
            finally:
                cores.put(cpu)

        def run(bug: Bug) -> Outcome:
            with_bug, clean = built[f"{bug.package}/{bug.name}"], built[bug.package]
            if with_bug is None or clean is None:
                return Outcome(False, 0, "does not build")
            try:
                inputs[bug.key].result()
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                return Outcome(False, 0, str(error))
            cpu = cores.get()
            try:
                return hunt(config, bug, with_bug, clean, inputs[bug.key].result(), cpu, seconds)
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:  # The others still get their turn.
                return Outcome(False, 0, str(error))
            finally:
                cores.put(cpu)

        good = True
        with ThreadPoolExecutor(len(config.cores)) as pool:
            # All of them first: a bug that waits for its inputs holds no core.
            inputs = {key: pool.submit(prepare, package, key) for package, key in
                      sorted({(b.package, b.key) for b in found if built[b.package]})}
            running = {pool.submit(run, bug): bug for bug in found}
            for done in as_completed(running):
                bug, outcome = running[done], done.result()
                good &= outcome.noticed
                said = "noticed" if outcome.noticed else "MISSED "
                print(f"{said} {bug.package}/{bug.name} after {outcome.seconds:.0f} s"
                      + ("" if outcome.noticed else f": {outcome.detail}"), flush=True)
        return good
