"""What the gate lets through."""

import os
import subprocess

import pytest

from warden.gate.change import Changed, changed, forbidden, problems


@pytest.mark.parametrize("path,status,mode,allowed", [
    ("harnesses/rpc/model.ml", "M", "100644", True),
    ("harnesses/rpc/old.ml", "D", "000000", True),
    ("harnesses/rpc/link.ml", "A", "120000", False),
    ("harnesses/rpc/run.sh", "A", "100755", False),
    ("harnesses/rpc", "A", "160000", False),
    ("shared/fragment.ml", "M", "100644", True),
    ("patches/a.patch", "A", "100644", True),
    ("packages/rpc.nix", "M", "100644", True),
    ("packages/rpc.nix", "D", "000000", False),
    ("planted/rpc/new.patch", "A", "100644", True),
    ("planted/rpc/old.patch", "M", "100644", False),
    ("planted/rpc/old.patch", "D", "000000", False),
    ("planted/README.md", "M", "100644", True),
    ("planted/README.md", "D", "000000", False),
    ("flake.nix", "M", "100644", False),
    ("flake.lock", "M", "100644", False),
    ("CLAUDE.md", "M", "100644", False),
    (".claude/settings.json", "A", "100644", False),
    ("harnesses/CLAUDE.md", "A", "100644", False),
])
def test_forbidden(path, status, mode, allowed):
    assert (forbidden(Changed(path, status, mode)) is None) == allowed


def test_changed(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit():
        git("add", "-A")
        git("commit", "-qm", "x")
        return git("rev-parse", "HEAD")

    git("init", "-q")
    for name in ("planted/a/b.patch", "harnesses/a/mit leerzeichen é.ml"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(name * 20)
    base = commit()
    assert problems(changed(tmp_path, base, base)) == ["nothing was changed"]
    (tmp_path / "harnesses/a/mit leerzeichen é.ml").write_text("x")
    good = commit()
    assert problems(changed(tmp_path, base, good)) == []
    git("mv", "planted/a/b.patch", "planted/a/c.patch")
    os.symlink("/etc/passwd", tmp_path / "harnesses/a/link")
    found = problems(changed(tmp_path, good, commit()))
    assert [f.split(":")[0] for f in found] == ["harnesses/a/link", "planted/a/b.patch"]
