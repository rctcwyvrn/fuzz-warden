"""The chat with the planner, without a screen and with a stand-in for the model."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from warden.agent.budget import used
from warden.chat import talk
from warden.chat.answer import answer
from warden.cli.jobs import in_full, listing
from warden.cli.unshelve import unshelve
from warden.config import load
from warden.plan.plan import plan
from warden.store.schema import open_store
from warden.work import jobs
from warden.work.withdraw import withdraw

ROOT = Path(__file__).parent.parent
GIT = ("git", "-c", "user.name=t", "-c", "user.email=t@localhost")


@pytest.fixture
def chatty(tmp_path):
    """Settings in a file, for other processes too. `says` is what the model will answer."""
    source, program = tmp_path / "source", tmp_path / "claude"
    source.mkdir()
    (source / "README.md").write_text("made up")
    for args in (("init", "-q", "-b", "main"), ("add", "."), ("commit", "-q", "-m", "c")):
        subprocess.run([*GIT, *args], cwd=source, check=True)
    program.write_text(f"#!/bin/sh\necho x >> {tmp_path}/calls\necho \"$@\" > {tmp_path}/arguments\ncat > {tmp_path}/task\n"
                       f"[ -e {tmp_path}/slow ] && sleep 2\ncat {tmp_path}/answer\n")
    program.chmod(0o755)
    lines = []
    for line in (ROOT / "example.toml").read_text().splitlines():
        key = line.split("=")[0].strip()
        lines.append({"state": f'state = "{tmp_path}/state"', "source": f'source = "{source}"',
                      "program": f'program = "{program}"'}.get(key, line))
    (tmp_path / "w.toml").write_text("\n".join(lines))
    config = load(tmp_path / "w.toml")
    assert config.state == tmp_path / "state" and config.agent.models["claude"].program == str(program)
    says(tmp_path, "nothing special")
    return config, open_store(config.state), tmp_path


def says(tmp_path, text, chosen=(), gone=(), **more):
    message = {"type": "result", "is_error": False, "total_cost_usd": 0.02,
               "structured_output": {"text": text, "reasons": "r", "jobs": list(chosen), "withdraw": list(gone)}} | more
    (tmp_path / "answer").write_text(json.dumps(message) + "\n")


def job(**more):
    return {"kind": "harness", "package": "jsonaf", "subject": "asked for", "goal": "g", "evidence": "e", "idea": 0} | more


def test_answer(chatty):
    config, conn, tmp_path = chatty
    assert answer(conn, config) is None
    for subject in ("first", "second"):
        jobs.add(conn, "harness", "jsonaf", subject, "g", "e")
    talk.say(conn, "drop job 2, and check the numbers")
    talk.say(conn, "what runs now?")
    says(tmp_path, "Two jobs wait.\n", [job(), job(package="nothing"), job(subject="first")],
         [{"job": 2, "reason": "not wanted"}, {"job": 9, "reason": "r"}])
    assert answer(conn, config).kind == "answered"
    task, given = (tmp_path / "task").read_text(), (tmp_path / "arguments").read_text()
    assert "check the numbers\n\nwhat runs now?" in task and "job 1, harness, waiting: first" in task
    assert "mcp__warden__query" in given and "Edit" not in given and "--max-budget-usd 1" in given
    assert (config.state / "chat/README.md").read_text() == "made up"
    said = talk.page(conn)
    for part in ("Two jobs wait.", "- withdrawn: job 2", "- not withdrawn: there is no job 9", "- added: job 3, harness, jsonaf: asked for",
                 "- not added: asked for: there is no package nothing", "- not added: first: a job with this subject is open or shelved"):
        assert part in said
    assert not talk.waiting(conn) and "is answering" not in said
    # What a person asked for goes first, and the list says so.
    assert listing(conn, time.time()).splitlines()[0].startswith("  3 waiting")
    assert "A person asked for it" in in_full(conn, 3) and "not wanted" in in_full(conn, 2)
    assert [jobs.begin(conn)[0]["id"] for _ in range(2)] == [3, 1]
    # It counts for no other agent, and a new agent loop leaves one that runs alone.
    assert used(conn, config.agent, "worker", time.time())[0] == used(conn, config.agent, "planner", time.time())[0] == 0
    conn.execute("insert into sessions (role, started_at) values ('chat', ?), ('triage', ?)", (time.time(), time.time()))
    jobs.recover(conn)
    assert [r["role"] for r in conn.execute("select role from sessions where ended_at is null")] == ["chat"]


def test_no_answer(chatty):
    config, conn, tmp_path = chatty
    talk.say(conn, "hello?")
    assert "is answering" in talk.page(conn)
    says(tmp_path, "", is_error=True, result="a made-up error", structured_output=None)
    assert answer(conn, config).kind == "failed"
    assert not talk.waiting(conn) and "no answer" in talk.page(conn) and "a made-up error" in talk.page(conn)
    assert "a made-up error" not in talk.told(conn)


def test_one_that_came_meanwhile(chatty):
    _, conn, _ = chatty
    first, second = talk.say(conn, "one"), talk.say(conn, "two")
    talk.reply(conn, "planner", "to the first", first)
    assert [m["id"] for m in talk.waiting(conn)] == [second]


def test_withdraw(chatty):
    _, conn, _ = chatty
    for subject in ("a", "b"):
        jobs.add(conn, "harness", "jsonaf", subject, "g", "e")
    jobs.begin(conn)
    for number, why in ((1, "job 1 is running"), (7, "no job 7")):
        with pytest.raises(ValueError, match=why):
            withdraw(conn, number, "r")
    withdraw(conn, 2, "r")
    assert jobs.begin(conn) is None and jobs.add(conn, "harness", "jsonaf", "b", "g", "e") is None
    assert unshelve(conn, [2], "wanted after all") == "waiting again: 2"


def test_plans_read_it(chatty):
    config, conn, tmp_path = chatty
    plan(conn, config)
    assert "in the chat" not in (tmp_path / "task").read_text()
    talk.say(conn, "more about numbers, please")
    plan(conn, config)
    assert "more about numbers, please" in (tmp_path / "task").read_text()


def test_only_one_answers(chatty):
    config, conn, tmp_path = chatty
    (tmp_path / "slow").touch()
    talk.say(conn, "one")
    command = [sys.executable, "-m", "warden", "--config", tmp_path / "w.toml", "answer"]
    both = [subprocess.Popen(command, cwd=ROOT) for _ in range(2)]
    while not (tmp_path / "calls").exists():
        time.sleep(0.05)
    assert [p.wait(30) for p in both] == [0, 0]
    assert (tmp_path / "calls").read_text() == "x\n"
    # One that comes too late for the answer that is being written gets its own.
    talk.say(conn, "two")
    late = subprocess.Popen(command, cwd=ROOT)
    while (tmp_path / "calls").read_text() == "x\n":
        time.sleep(0.05)
    talk.say(conn, "three")
    assert late.wait(30) == 0 and not talk.waiting(conn)
    assert conn.execute("select count(*) from chat where who = 'planner'").fetchone()[0] == 3


def test_an_error_is_shown(chatty):
    config, conn, tmp_path = chatty
    talk.say(conn, "one")
    subprocess.run(["rm", "-r", tmp_path / "source"], check=True)
    done = subprocess.run([sys.executable, "-m", "warden", "--config", tmp_path / "w.toml", "answer"], cwd=ROOT, check=False, capture_output=True)
    assert done.returncode and "CalledProcessError" in talk.page(conn) and not talk.waiting(conn)
