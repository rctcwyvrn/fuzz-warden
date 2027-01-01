"""Changes that go in, and come out again."""

import time

import pytest
from test_agents import says
from test_develop import harnesses  # noqa: F401  A fixture.

from warden.develop.tree import commit as commit_files
from warden.develop.tree import export, git
from warden.gate.gate import Verdict
from warden.loop import turn as turning
from warden.merge import merge as merging
from warden.merge import probation as watching
from warden.merge.branch import Conflict, combine, move, tip, up_to_date
from warden.store.schema import open_store
from warden.work import findings, jobs

README = "harnesses/jsonaf/README.md"


@pytest.fixture
def state(harnesses):  # noqa: F811
    settings, config, base = harnesses
    return settings, config, base, open_store(config.state)


def change(config, parent, path, text, home):
    export(config.source, parent, home)
    with (home / path).open("a") as file:
        file.write(text)
    return commit_files(config.source, parent, home, "x")


def shown(config, commit, path=README):
    return git(config.source, "show", f"{commit}:{path}")


def merged(conn, config, base, head, subject="s"):
    jobs.add(conn, "harness", "jsonaf", subject, "g", "e")
    job, attempt = jobs.begin(conn)
    number = merging.merge(conn, config, attempt, base, head)
    jobs.end(conn, attempt, "succeeded", "good", head)
    return job["id"], conn.execute("select * from merges where id = ?", (number,)).fetchone()


def test_branch(state, tmp_path):
    _, config, base, _ = state
    assert up_to_date(config) == base == tip(config.source, "agent")
    mine = change(config, base, README, "mine\n", tmp_path / "a")
    move(config, base, mine)
    with pytest.raises(Exception, match="update-ref|returned"):
        move(config, base, mine)  # It is not there any more.
    assert up_to_date(config) == mine
    # People go on, on main: in another file, and then in the same place.
    theirs = change(config, base, "README.md", "theirs\n", tmp_path / "b")
    git(config.source, "update-ref", "refs/heads/main", theirs)
    both = up_to_date(config)
    assert shown(config, both).endswith("mine") and shown(config, both, "README.md").endswith("theirs") and up_to_date(config) == both
    git(config.source, "update-ref", "refs/heads/main", change(config, theirs, README, "other\n", tmp_path / "c"))
    with pytest.raises(Conflict, match="README"):
        up_to_date(config)
    assert tip(config.source, "agent") == both
    git(config.source, "switch", "-q", "-f", "agent")
    with pytest.raises(RuntimeError, match="checked out"):
        move(config, both, mine)


def test_merge_and_revert(state, tmp_path):
    _, config, _, conn = state
    base = up_to_date(config)
    first = change(config, base, "harnesses/jsonaf/json_text.ml", "\n(* first *)\n", tmp_path / "a")
    job, one = merged(conn, config, base, first)
    assert one["packages"] == "jsonaf" and one["state"] == "probation" and tip(config.source, "agent") == first
    newest = "select commit_id from builds order by built_at desc limit 1"
    assert conn.execute(newest).fetchone()[0] == first
    second = change(config, first, README, "second\n", tmp_path / "b")
    move(config, first, second)
    made = merging.revert(conn, config, one, "it floods")
    assert "first" not in shown(config, made, "harnesses/jsonaf/json_text.ml") and shown(config, made).endswith("second")
    assert conn.execute(newest).fetchone()[0] == made
    assert conn.execute("select state from jobs where id = ?", (job,)).fetchone()[0] == "waiting"
    assert "it floods" in jobs.history(conn, job)[0]["reason"]
    with pytest.raises(Conflict):
        combine(config.source, second, change(config, base, README, "clash\n", tmp_path / "d"), base)


def lease(conn, commit, state_="ended", hours=0.0, crashes=0, reason=None):
    target = conn.execute("select t.id from targets t join builds b on b.id = t.build_id where b.commit_id = ? limit 1", (commit,)).fetchone()[0]
    number = conn.execute("insert into leases (target_id, variant, cpu, unit, manager, started_at, state, cpu_seconds, reason)"
                          " values (?, 'plain', 1, ?, 'm', 1, ?, ?, ?)", (target, str(time.time_ns()), state_, hours * 3600, reason)).lastrowid
    conn.execute("insert into samples values (?, 1, 1, 1, 1, ?, 0, 100)", (number, crashes))
    return target


def test_probation(state, tmp_path, monkeypatch):
    _, config, _, conn = state
    base = up_to_date(config)
    hunted = []
    monkeypatch.setattr(watching, "lost_bugs", lambda _, merge: hunted.append(merge["id"]) or [])
    head = change(config, base, "harnesses/jsonaf/json_text.ml", "\n(* 1 *)\n", tmp_path / "a")
    _, one = merged(conn, config, base, head)
    lease(conn, head, hours=20, crashes=500)
    assert watching.probation(conn, config) == [] and not hunted  # Crashes may be real.
    lease(conn, head, hours=5)
    assert watching.probation(conn, config) == [f"merge {one['id']} passed its probation"] and hunted == [one["id"]]
    # Two more. The later one is blamed, and the other gets a fresh look.
    later = change(config, head, "harnesses/jsonaf/json_text.ml", "\n(* 2 *)\n", tmp_path / "b")
    merged(conn, config, head, later, "two")
    last = change(config, later, "harnesses/jsonaf/json_text.ml", "\n(* 3 *)\n", tmp_path / "c")
    merged(conn, config, later, last, "three")
    target = lease(conn, last, hours=1, crashes=500)
    conn.execute("insert into crash_groups values (9, 'k', 'crash', 'e', 'f')")
    conn.execute("insert into crashes values (9, ?, 'd', 'p', 1, 1, 9)", (target,))
    job = conn.execute("select * from jobs limit 1").fetchone()
    findings.add(conn, job, last, 9, "harness", "the model is wrong", "x")
    [said] = watching.probation(conn, config)
    assert "reverted merge 3" in said and "the model is wrong" in said
    assert [r["state"] for r in conn.execute("select state from merges order by id")] == ["kept", "probation", "reverted"]


def test_what_does_not_run_is_reverted(state, tmp_path):
    _, config, _, conn = state
    base = up_to_date(config)
    head = change(config, base, "harnesses/jsonaf/json_text.ml", "\n(* 1 *)\n", tmp_path / "a")
    merged(conn, config, base, head)
    for _ in range(config.max_failures):
        lease(conn, head, "failed", reason="stability 60%")
    [said] = watching.probation(conn, config)
    assert "stability 60%" in said
    assert git(config.source, "rev-parse", "agent^{tree}") == git(config.source, "rev-parse", f"{base}^{{tree}}")


def test_turn_merges(state, tmp_path, monkeypatch):
    settings, config, base, conn = state
    monkeypatch.setattr(turning, "gate", lambda *_, **__: Verdict([], ["more"]))
    answer = {"changed": True, "summary": "s", "facts": [], "suspects": [], "objections": []}
    program = says(tmp_path, f"[ -d harnesses ] && echo more >> {README}", structured_output=answer)
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    assert "Merge 1, on probation" in turning.turn(conn, config, settings, program)
    first = tip(config.source, "agent")
    assert shown(config, first).endswith("more") and git(config.source, "rev-parse", "main") == base
    jobs.add(conn, "harness", "jsonaf", "t", "g", "e")
    turning.turn(conn, config, settings, program)
    assert shown(config, tip(config.source, "agent")).endswith("more\nmore")  # It builds on the first.
