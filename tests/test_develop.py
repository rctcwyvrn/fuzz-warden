"""What an agent leaves behind must not reach further than it should."""

import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

from warden.campaign.sandbox import sandbox
from warden.develop.tree import commit, export, git


@pytest.fixture
def repository(tmp_path):
    here = tmp_path / "repository"
    here.mkdir()
    git(here, "init", "-q", "-b", "main")
    (here / "harnesses").mkdir()
    (here / "harnesses/a.ml").write_text("let x = 1\n")
    (here / ".gitignore").write_text("*.log\n")
    git(here, "add", "-A")
    git(here, "commit", "-qm", "base")
    return here


def test_tree(repository, tmp_path):
    base, work = git(repository, "rev-parse", "HEAD"), tmp_path / "work"
    export(repository, base, work)
    assert sorted(p.name for p in work.iterdir()) == [".gitignore", "harnesses"]
    same = commit(repository, base, work, "same")
    assert git(repository, "rev-parse", f"{same}^{{tree}}") == git(repository, "rev-parse", f"{base}^{{tree}}")
    (work / "harnesses/a.ml").unlink()
    (work / "harnesses/b.log").write_text("ignored")
    changed = commit(repository, base, work, "changed")
    assert git(repository, "ls-tree", "-r", "--name-only", changed).split() == [".gitignore", "harnesses/b.log"]
    assert git(repository, "status", "--porcelain") == "" and git(repository, "rev-parse", "main") == base


def test_tree_trap(repository, tmp_path):
    base, work, ran = git(repository, "rev-parse", "HEAD"), tmp_path / "work", tmp_path / "ran"
    export(repository, base, work)
    program = tmp_path / "program"
    program.write_text(f"#!/bin/sh\ntouch {ran}\n")
    program.chmod(0o755)
    subprocess.run(["git", "init", "-q", work], check=True)
    subprocess.run(["git", "-C", work, "config", "core.fsmonitor", program], check=True)
    subprocess.run(["git", "-C", work, "status"], check=True, capture_output=True)
    assert ran.exists()  # The trap works,
    ran.unlink()
    made = commit(repository, base, work, "trap")
    assert not ran.exists()  # and does not catch us.
    assert ".git/" not in git(repository, "ls-tree", "-r", "--name-only", made)


def inside(script, writes):
    shell, python = (Path(shutil.which(name)).resolve() for name in ("bash", "python3"))
    return subprocess.run(sandbox([shell, "-c", script.replace("PYTHON", str(python))], writes),
                          check=False, capture_output=True, text=True, timeout=20)


def test_sandbox(tmp_path):
    (tmp_path / "secret").write_text("x")
    mine = tmp_path / "mine"
    mine.mkdir()
    assert inside("echo made > file", mine).returncode == 0 and (mine / "file").read_text() == "made\n"
    for place in (Path.home(), tmp_path / "secret", "/run/user", "/etc/passwd"):
        assert inside(f"[ ! -e {place} ]", mine).returncode == 0, place
    assert inside("echo x > /nix/store/x", mine).returncode != 0
    with socket.create_server(("127.0.0.1", 0)) as server:
        connect = f"PYTHON -c 'import socket; socket.create_connection((\"127.0.0.1\", {server.getsockname()[1]}), 2)'"
        refused = inside(connect, mine)
        assert refused.returncode != 0 and "Connection refused" in refused.stderr
    environment = inside(f"cat /proc/{os.getpid()}/environ", mine)
    assert environment.returncode != 0
