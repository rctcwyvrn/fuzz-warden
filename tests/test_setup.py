"""The questions of `setup-agents`, and what they make of a settings file."""

import os
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

from warden.agent.model import ROLES
from warden.config import load
from warden.setup.setup import setup
from warden.setup.write import blocks

EXAMPLE = (Path(__file__).parent.parent / "example.toml").read_text()
FUZZ_ONLY = EXAMPLE[:EXAMPLE.index("# Only for `agent`")] + EXAMPLE[EXAMPLE.index("[packages.jsonaf]"):]


@pytest.fixture
def answers(tmp_path, monkeypatch):
    """Runs the setup with these answers, and returns what it said. All have to be used."""
    for name in ("claude", "opencode"):
        (tmp_path / name).write_text("")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))

    def run(text, *lines, keys=()):
        (tmp_path / "w.toml").write_text(text)
        left, secrets, said = list(lines), list(keys), []
        setup(tmp_path / "w.toml", lambda _: left.pop(0), lambda _: secrets.pop(0), said.append, tmp_path / "keys")
        assert not left and not secrets
        return "\n".join(said)
    return run


def test_primary_and_fallback_for_each(answers, tmp_path):
    first = ["1", "", "3", "gpt", "1", "4", "", "20"]  # Claude and its model; OpenAI, model, prices, a day
    said = answers(FUZZ_ONLY, *first, *["", ""] * 2, "", "-", *["", ""], "", "", keys=["secret"])
    config = load(tmp_path / "w.toml")
    agent = config.agent
    assert agent.roles["planner"] == agent.roles["explorer"] == ("claude", "openai") and agent.roles["triage"] == ("claude",)
    # Nobody should review their own change.
    assert agent.roles["reviewer"] == ("openai", "claude")
    assert agent.models["openai"].usd_per_million.cached_input == 1 and agent.models["openai"].usd_a_day == 20
    key = agent.models["openai"].api_key_file
    assert key.read_text() == "secret\n" and key.stat().st_mode & 0o777 == 0o600
    assert "secret" not in said and "secret" not in (tmp_path / "w.toml").read_text()
    assert not set(agent.cores) & set(config.cores)


def test_again_keeps_what_is_there(answers, tmp_path):
    answers(EXAMPLE, *[""] * 12)
    once = (tmp_path / "w.toml").read_text()
    assert load(tmp_path / "w.toml") == load(Path(__file__).parent.parent / "example.toml")
    assert "# No target waits longer than this" in once and "# push_to" in once
    answers(once, *[""] * 12)
    assert (tmp_path / "w.toml").read_text() == once


def test_settings_from_before(answers, tmp_path):
    at = EXAMPLE.index("# Any number of models")
    old = EXAMPLE[:at].replace('branch =', 'model = "opus"\nbranch =') + (
        '[agent.opencode]\nprogram = "opencode"\nfirst = true\n\n' + EXAMPLE[EXAMPLE.index("[packages.jsonaf]"):])
    answers(old, "1", "sonnet", "-", *["", ""] * 5)
    agent = load(tmp_path / "w.toml").agent
    assert agent.models.keys() == {"claude"} and agent.models["claude"].model == "sonnet" and agent.cores == (7,)


def test_wrong_answers_are_asked_again(answers, tmp_path):
    answers(FUZZ_ONLY, "", "99", "x", "1", "", "1", "-", *["", ""] * 5)
    assert load(tmp_path / "w.toml").agent.roles == dict.fromkeys(ROLES, ("claude",))


def test_two_models_of_one_provider(answers, tmp_path):
    answers(FUZZ_ONLY, "1", "opus", "9", "sonnet", *["", ""] * 5)
    assert load(tmp_path / "w.toml").agent.roles["planner"] == ("claude", "claude-sonnet")


def test_program_is_missing(answers, tmp_path):
    (tmp_path / "opencode").unlink()
    answers(FUZZ_ONLY, "3", "1", "", "-", *["", ""] * 5)
    assert load(tmp_path / "w.toml").agent.models.keys() == {"claude"}


def test_takes_a_core_only_if_none_is_free(answers, tmp_path, monkeypatch):
    monkeypatch.setattr(os, "sched_getaffinity", lambda _: {0, 1, 2})
    for cores, daemon, its in (("[0, 1]", (0, 1), (2,)), ("[0, 1, 2]", (0, 1), (2,)), ("[\n  0,\n  1,\n  2,\n]", (0, 1), (2,))):
        answers(FUZZ_ONLY.replace("cores = [6]", f"cores = {cores}"), "1", "", "-", *["", ""] * 5)
        config = load(tmp_path / "w.toml")
        assert config.cores == daemon and config.agent.cores == its


def test_nothing_is_lost_when_it_stops(answers, tmp_path):
    with pytest.raises(SystemExit):
        setup_stopped(tmp_path)
    assert (tmp_path / "w.toml").read_text() == FUZZ_ONLY


def setup_stopped(tmp_path):
    (tmp_path / "w.toml").write_text(FUZZ_ONLY)
    def stop(_):
        raise EOFError
    setup(tmp_path / "w.toml", stop, stop, lambda _: None, tmp_path / "keys")


def test_read_only_settings_are_shown(answers, tmp_path, monkeypatch):
    monkeypatch.setattr("warden.setup.setup.os", SimpleNamespace(access=lambda *_: False, W_OK=os.W_OK))
    said = answers(FUZZ_ONLY, "1", "", "-", *["", ""] * 5)
    assert (tmp_path / "w.toml").read_text() == FUZZ_ONLY and "[agent.roles]" in said


def test_blocks():
    found = blocks("a = 1\n\n# about b\n[b]\nc = 2\n")
    assert [name for name, _ in found] == ["", "b"] and found[1][1][0] == "# about b\n"
    assert tomllib.loads("".join(line for _, lines in found for line in lines)) == {"a": 1, "b": {"c": 2}}
