"""The old harness with the new planted bugs."""

import os
import subprocess
import tempfile
from pathlib import Path


def probe(repository: Path, base: str, head: str) -> str:
    """Returns a commit that is on no branch: [base], with planted/ as in [head]."""
    with tempfile.TemporaryDirectory() as work:
        who = {f"GIT_{role}_{what}": value for role in ("AUTHOR", "COMMITTER")
               for what, value in (("NAME", "fuzz-warden"), ("EMAIL", "fuzz-warden@localhost"))}

        def git(*args: str) -> str:
            return subprocess.run(["git", "-C", repository, *args], check=True, capture_output=True, text=True,
                                  env=os.environ | who | {"GIT_INDEX_FILE": f"{work}/index"}).stdout.strip()

        git("read-tree", base)
        # With force, or git refuses if the checkout has another version of a file. Only this index is changed.
        git("rm", "-r", "-q", "-f", "--cached", "--ignore-unmatch", "planted")
        git("read-tree", "--prefix=planted/", f"{head}:planted")
        return git("commit-tree", git("write-tree"), "-p", base, "-m", "The old harness with the new planted bugs")
