"""What an agent leaves behind must not reach further than it should."""

import dataclasses
import json
import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

from warden.agent import run as running
from warden.agent.outcome import Outcome
from warden.build.attempt import attempt
from warden.campaign.sandbox import sandbox
from warden.agent.model import Model, Price
from warden.config import load
from warden.develop.bench import Bench
from warden.develop.develop import develop
from warden.develop.tree import commit, export, git
from warden.develop.unreached import by_file, lines, summary
from warden.develop.workspace import prepare
from warden.loop.turn import turn
from warden.store.schema import open_store
from warden.work import facts, jobs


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


def test_unreached(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.ml").write_text("let f = function\n  | 0 -> 1\n  | _ -> 2\n")
    lcov = ("SF:/nix/store/x/share/coverage/source/src/a.ml\nBRDA:2,0,1,0\nBRDA:3,0,2,7\nend_of_record\n"
            "SF:/nix/store/x/share/coverage/source/sequence/h.ml\nBRDA:1,0,1,0\nend_of_record\n"
            "SF:dependencies/base/src/b.ml\nBRDA:1,0,1,0\nend_of_record\n")
    files = by_file(lcov, {"sequence"})
    assert files == {"src/a.ml": (1, 2, [2])}
    assert by_file(lcov, {"sequence"}, frozenset({"src/a.ml"})) == {}
    assert "1 of     2" in summary(files) and lines(files, "src/a.ml", tmp_path).split() == ["2", "|", "0", "->", "1"]
    with pytest.raises(ValueError):
        lines(files, "../secret", tmp_path)


HARNESSES = Path(os.environ.get("HARNESSES") or "/nonexistent")  # a repository that the agents may change


@pytest.fixture
def harnesses(tmp_path):
    if not HARNESSES.is_dir():
        pytest.skip("HARNESSES is not set to a repository of harnesses")
    here = tmp_path / "harnesses"
    subprocess.run(["git", "clone", "-q", "--branch", "main", HARNESSES, here], check=True)
    settings = tmp_path / "settings.toml"
    text = (Path(__file__).parent.parent / "example.toml").read_text()
    for old, new in (("~/.local/state/fuzz-warden-example", str(tmp_path / "state")), ('"wardenex"', f'"wardendev{os.getpid()}"'),
                     ("~/code/harnesses", str(here)), ("cores = [6]", "cores = [0]"), ("cores = [7]", "cores = [1]")):
        assert text.count(old) == 1
        text = text.replace(old, new)
    text += "".join(f"[packages.{p.stem}]\n" for p in sorted((here / "packages").iterdir()) if p.stem != "jsonaf")
    settings.write_text(text)
    return settings, load(settings), git(here, "rev-parse", "main")


def test_bench(harnesses):
    _, config, base = harnesses
    fuzzer = attempt(config.source, base, "jsonaf", config.state / "root").path
    bench = Bench(config, prepare(config.state / "w", config.source, base, fuzzer), "jsonaf", base)
    with pytest.raises(ValueError, match="build first"):
        bench.fuzz("x", 10)
    target = "sequence/json_text.ml/parse"
    assert target in bench.build()
    said = bench.fuzz(target, 12)
    assert "no crashes" in said and "branches of the library" in said
    assert "src/jsonaf.ml" in bench.unreached(target, "") and bench.unreached(target, "src/jsonaf.ml")
    for wrong in (("id:0", []), ("../../x", []), ("id:0", ["LD_PRELOAD"])):
        with pytest.raises(ValueError):
            bench.replay(target, *wrong)
    with pytest.raises(ValueError, match="there is no"):
        bench.planted("nothing", 10)
    (bench.workspace.repository / "flake.nix").write_text("{}")
    with pytest.raises(ValueError, match="not the agent's"):
        bench.build()


def test_develop(harnesses, tmp_path):
    settings, config, base = harnesses
    conn = open_store(config.state)
    jobs.add(conn, "harness", "jsonaf", "a subject", "a goal", "some evidence")
    answer = {"changed": True, "summary": "s", "facts": [{"text": "f", "command": "c"}], "suspects": []}
    program = tmp_path / "claude"
    program.write_text("#!/bin/sh\ncat > ../task\necho more >> harnesses/jsonaf/README.md\n"
                       f"echo '{json.dumps({'type': 'result', 'is_error': False, 'structured_output': answer})}'\n")
    program.chmod(0o755)
    job, number = jobs.begin(conn)
    got = develop(conn, config, settings, job, number, base, program=str(program))
    assert git(config.source, "diff", "--name-only", base, got.commit) == "harnesses/jsonaf/README.md"
    assert git(config.source, "rev-parse", f"refs/warden/attempt-{number}") == got.commit
    assert git(config.source, "rev-parse", "main") == base
    said = (config.state / "attempts" / str(number) / "task").read_text()
    assert "a goal" in said and "some evidence" in said and "refused" not in said
    assert [f["text"] for f in facts.current(conn, "jsonaf", base)] == ["f"]
    answer["changed"] = False
    jobs.end(conn, number, "failed", "it was too slow")
    program.write_text(program.read_text().replace('"changed": true', '"changed": false'))
    job, number = jobs.begin(conn)
    assert develop(conn, config, settings, job, number, base, program=str(program)).commit is None
    assert "it was too slow" in (config.state / "attempts" / str(number) / "task").read_text()


def test_goes_on_from_the_refused_change(harnesses, tmp_path):
    settings, config, base = harnesses
    conn = open_store(config.state)
    jobs.add(conn, "harness", "jsonaf", "a subject", "a goal", "some evidence")
    answer = {"changed": True, "summary": "s", "facts": [], "suspects": []}
    program = tmp_path / "claude"
    made = []
    for name in ("one", "two"):
        program.write_text(f"#!/bin/sh\ncat > ../task\necho {name} >> harnesses/jsonaf/README.md\n"
                           f"echo '{json.dumps({'type': 'result', 'is_error': False, 'structured_output': answer})}'\n")
        program.chmod(0o755)
        job, number = jobs.begin(conn)
        made.append(develop(conn, config, settings, job, number, base, program=str(program)).commit)
        jobs.end(conn, number, "failed", "an objection", made[-1])
    assert git(config.source, "show", f"{made[1]}:harnesses/jsonaf/README.md").endswith("one\ntwo")
    assert git(config.source, "rev-parse", f"{made[1]}^") == base
    said = (config.state / "attempts" / str(number) / "task").read_text()
    assert "Attempt 1: an objection" in said and "start with the change of attempt 1" in said and "+one" in said


def test_goes_on_from_what_was_left(harnesses, tmp_path):
    settings, config, _ = harnesses
    config = dataclasses.replace(config, agent=dataclasses.replace(config.agent, session_minutes=0.05))
    conn = open_store(config.state)
    jobs.add(conn, "harness", "jsonaf", "a subject", "a goal", "some evidence")
    program = tmp_path / "claude"
    program.write_text("#!/bin/sh\ncat > ../task\necho half >> harnesses/jsonaf/README.md\nexec sleep 60\n")
    program.chmod(0o755)
    said = turn(conn, config, settings, program=str(program))
    assert said.startswith("failed") and "not done after" in said and "is kept" in said
    left = jobs.changes(conn, 1)
    assert [(c["id"], c["finished"]) for c in left] == [(1, 0)]
    assert git(config.source, "rev-parse", "refs/warden/attempt-1") == left[0]["commit_id"]
    # The next one changes nothing, so there is nothing new to keep.
    program.write_text("#!/bin/sh\ncat > ../task\ntail -n 1 harnesses/jsonaf/README.md > ../seen\nexec sleep 60\n")
    assert "is kept" not in turn(conn, config, settings, program=str(program))
    home = config.state / "attempts/2"
    assert (home / "seen").read_text() == "half\n" and "nobody has judged" in (home / "task").read_text()
    assert [c["id"] for c in jobs.changes(conn, 1)] == [1]


def test_next_model_starts_anew(harnesses, tmp_path, monkeypatch):
    settings, config, base = harnesses
    other = Model("opencode", "opencode", "m", "http://x/v1", None, Price(1, 1, 1), 5)
    config = dataclasses.replace(config, agent=dataclasses.replace(
        config.agent, models=config.agent.models | {"other": other}, roles=config.agent.roles | {"developer": ("claude", "other")}))
    conn = open_store(config.state)
    jobs.add(conn, "harness", "jsonaf", "a subject", "a goal", "some evidence")
    program = tmp_path / "claude"
    program.write_text("#!/bin/sh\necho half >> harnesses/jsonaf/README.md\ntouch harnesses/jsonaf/new.ml ../library/new.ml\n"
                       """echo '{"type": "result", "is_error": true, "api_error_status": 429}'\n""")
    program.chmod(0o755)
    seen = []

    def opencode(model, session, log, minutes, usd):
        readme = (session.directory / "harnesses/jsonaf/README.md").read_text()
        seen.append(("half" in readme.splitlines(), *(p.exists() for p in (
            session.directory / "harnesses/jsonaf/new.ml", session.also[0] / "new.ml", session.also[0]))))
        (session.directory / "harnesses/jsonaf/README.md").write_text(readme + "whole\n")
        return Outcome("answered", {"changed": True, "summary": "s", "facts": [], "suspects": []}, "")

    monkeypatch.setitem(running.RUNNERS, "opencode", lambda *_: Outcome("failed", None, "broken"))
    job, number = jobs.begin(conn)
    got = develop(conn, config, settings, job, number, base, program=str(program))
    # The second left nothing, and what the first one left is not lost.
    assert got.commit is None and "+half" in git(config.source, "diff", base, got.unfinished)
    monkeypatch.setitem(running.RUNNERS, "opencode", opencode)
    conn.execute("delete from events")  # The limit is over.
    got = develop(conn, config, settings, job, number, base, program=str(program))
    assert got.unfinished is None and seen == [(False, False, False, True)]
    assert git(config.source, "diff", "--name-only", base, got.commit) == "harnesses/jsonaf/README.md"
    added = [x for x in git(config.source, "diff", base, got.commit).splitlines() if x.startswith("+") and not x.startswith("+++")]
    assert added == ["+whole"]


def test_turn(harnesses, tmp_path):
    settings, config, _ = harnesses
    config = dataclasses.replace(config, agent=dataclasses.replace(config.agent, limit_pause_minutes=0))
    conn = open_store(config.state)
    assert turn(conn, config, settings) is None
    jobs.add(conn, "harness", "jsonaf", "a subject", "a goal", "some evidence")
    program = tmp_path / "claude"
    def says(**more):
        message = {"type": "result", "is_error": False} | more
        program.write_text(f"#!/bin/sh\necho more >> harnesses/jsonaf/README.md\necho '{json.dumps(message)}'\n")
        program.chmod(0o755)
        return turn(conn, config, settings, program=str(program))
    assert "the job is waiting" in says(is_error=True, api_error_status=429)
    answer = {"changed": True, "summary": "only words", "facts": [], "suspects": []}
    came = says(structured_output=answer)
    assert came.startswith("failed") and "only words" in came and "makes nothing better" in came
    assert "shelved" in says(structured_output=answer | {"changed": False})
    assert [a["outcome"] for a in conn.execute("select outcome from attempts order by id")] == ["interrupted", "failed", "failed"]
