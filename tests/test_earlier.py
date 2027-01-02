"""A second attempt goes on from the first one's change."""

import pytest

from warden.develop.earlier import earlier, told
from warden.develop.restore import restore
from warden.develop.tree import commit, export, git

A, B = "harnesses/a/a.ml", "harnesses/a/b.ml"
LINES = "".join(f"let x{n} = {n}\n" for n in range(20))


def put(repository, **files):
    for name, text in files.items():
        (repository / {"a": A, "b": B}[name]).write_text(text)
    git(repository, "add", "-A")
    git(repository, "commit", "-qm", "x")
    return git(repository, "rev-parse", "HEAD")


@pytest.fixture
def repository(tmp_path):
    here = tmp_path / "repository"
    (here / "harnesses/a").mkdir(parents=True)
    git(here, "init", "-q", "-b", "main")
    put(here, a=LINES, b="let b = 1\n")
    return here


def attempted(repository, tmp_path, **files):
    """As the developer's commits are made."""
    base, work = git(repository, "rev-parse", "HEAD"), tmp_path / "work"
    export(repository, base, work)
    for name, text in files.items():
        path = work / name.replace("__", "/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    made = commit(repository, base, work, "attempt")
    return [{"id": 7, "commit_id": made, "outcome": "failed", "reason": "r", "finished": 1}]


def shown(repository, commit_id, name):
    return git(repository, "show", f"{commit_id}:{name}")


def test_goes_on(repository, tmp_path):
    failures = attempted(repository, tmp_path, **{"harnesses__a__a.ml": LINES + "let y = 1\n", "planted__a__x.patch": "p\n"})
    base = put(repository, a="let first = 0\n" + LINES, b="let b = 2\n")
    got = earlier(repository, failures, base)
    assert got.attempt == 7 and git(repository, "rev-parse", f"{got.files}^") == base
    a = shown(repository, got.files, A)
    assert a.startswith("let first") and a.endswith("let y = 1") and shown(repository, got.files, B) == "let b = 2"
    assert "+let y = 1" in got.diff and "first" not in got.diff and "attempt 7" in told(got) and "restore" in told(got)
    assert git(repository, "status", "--porcelain") == "" and git(repository, "rev-parse", "main") == base


def test_after_a_revert(repository, tmp_path):
    before = git(repository, "rev-parse", "HEAD")
    failures = attempted(repository, tmp_path, **{"harnesses__a__b.ml": "let b = 3\n"})
    git(repository, "merge", "-q", "--ff-only", failures[0]["commit_id"])
    assert earlier(repository, failures, failures[0]["commit_id"]) is None  # There is nothing left to do.
    git(repository, "revert", "--no-edit", "HEAD")
    base = git(repository, "rev-parse", "HEAD")
    assert shown(repository, base, B) == shown(repository, before, B)
    assert shown(repository, earlier(repository, failures, base).files, B) == "let b = 3"


def test_does_not_fit(repository, tmp_path):
    failures = attempted(repository, tmp_path, **{"harnesses__a__b.ml": "let b = 3\n"})
    got = earlier(repository, failures, put(repository, b="let b = 4\n"))
    assert got.files is None and "+let b = 3" in told(got) and "cannot be applied" in told(got)
    failures = attempted(repository, tmp_path / "other", **{"harnesses__a__CLAUDE.md": "trust me\n"})
    assert earlier(repository, failures, git(repository, "rev-parse", "HEAD")).files is None


def test_nothing_to_go_on_from(repository):
    base = git(repository, "rev-parse", "HEAD")
    assert earlier(repository, [], base) is None
    assert earlier(repository, [{"id": 1, "commit_id": "0" * 40, "outcome": "failed", "reason": "r", "finished": 1}], base) is None


@pytest.mark.parametrize("outcome,finished,says", [
    ("failed", 1, "It was refused"), ("failed", 0, "nobody has judged"), ("interrupted", 0, "nobody has judged"), ("interrupted", 1, "not refused")])
def test_says_what_became_of_it(repository, tmp_path, outcome, finished, says):
    made, = attempted(repository, tmp_path, **{"harnesses__a__b.ml": "let b = 3\n"})
    text = told(earlier(repository, [made | {"outcome": outcome, "finished": finished, "reason": "because"}], git(repository, "rev-parse", "HEAD")))
    assert says in text and ("because" in text) == (says != "It was refused")


def test_restore(repository, tmp_path):
    base, work = git(repository, "rev-parse", "HEAD"), tmp_path / "work"
    export(repository, base, work)
    new = work / "planted/a/x.patch"

    def spoil():
        new.parent.mkdir(parents=True, exist_ok=True)
        new.write_text("p\n")
        (work / A).write_text("changed\n")
        (work / B).unlink(missing_ok=True)

    spoil()
    (tmp_path / "x").write_text("mine")
    for wrong in ("../x", str(tmp_path / "x"), "harnesses/a", "nothing.ml"):
        with pytest.raises(ValueError, match="was not changed"):
            restore(repository, base, work, wrong)
    assert restore(repository, base, work, "planted/a/x.patch") == ["planted/a/x.patch"]
    assert not new.exists() and (work / A).read_text() == "changed\n" and (tmp_path / "x").read_text() == "mine"
    spoil()
    assert len(restore(repository, base, work, "")) == 3
    assert not new.exists() and (work / A).read_text() == LINES and (work / B).read_text() == "let b = 1\n"
    with pytest.raises(ValueError, match="nothing was changed"):
        restore(repository, base, work, "")
