"""The agent's branch goes elsewhere when it changes, and overwrites nothing there."""

import contextlib
from types import SimpleNamespace

import pytest

from warden.cli import agent as loop
from warden.develop.tree import git
from warden.merge.push import push
from warden.store.schema import open_store


@pytest.fixture
def box(tmp_path):
    """A source with main and agent, an empty repository, and a store."""
    source, there = tmp_path / "source", tmp_path / "there"
    for path, more in ((source, ()), (there, ("--bare",))):
        path.mkdir()
        git(path, "init", "-q", "-b", "main", *more)
    (source / "a").write_text("a\n")
    git(source, "add", "a")
    git(source, "commit", "-qm", "a")
    git(source, "branch", "agent")
    config = SimpleNamespace(source=source, state=tmp_path / "state", agent=SimpleNamespace(branch="agent", push_to=str(there)))
    config.state.mkdir()
    return config, there, open_store(config.state)


def go_on(repository, name):
    """A commit more on agent."""
    new = git(repository, "commit-tree", "agent^{tree}", "-p", "agent", "-m", name)
    git(repository, "update-ref", "refs/heads/agent", new)
    return new


def test_pushes_what_changed(box, tmp_path):
    config, there, conn = box
    assert "pushed agent" in push(conn, config) and push(conn, config) is None
    new = go_on(config.source, "b")
    assert new in push(conn, config) and push(conn, config) is None
    assert git(there, "for-each-ref", "--format=%(refname) %(objectname)") == f"refs/heads/agent {new}"  # And no main.
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q", "--bare")
    config.agent.push_to = str(other)
    assert "pushed agent" in push(conn, config) and git(other, "rev-parse", "agent") == new


def test_never_overwrites(box, tmp_path):
    config, there, conn = box
    push(conn, config)
    theirs = go_on(there, "theirs")
    go_on(config.source, "ours")
    for _ in range(2):  # It tries again, and says so again.
        assert "is not pushed" in push(conn, config)
    assert git(there, "rev-parse", "agent") == theirs
    config.agent.push_to = str(tmp_path / "nowhere")
    assert "is not pushed" in push(conn, config)


def test_off(box):
    config, there, conn = box
    config.agent.push_to = None
    assert push(conn, config) is None and git(there, "for-each-ref") == ""


def test_every_round_pushes(box, monkeypatch, capsys):
    config, there, _ = box
    monkeypatch.setattr(loop, "apart", contextlib.nullcontext)
    monkeypatch.setattr(loop, "step", lambda *_: ("did a job", 0))
    loop.agent(config, None, once=True)
    assert "did a job\npushed agent" in capsys.readouterr().out
    assert git(there, "rev-parse", "agent") == git(config.source, "rev-parse", "agent")
