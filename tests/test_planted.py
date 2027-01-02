"""Only the right failure, and only with the bug, may count as noticed."""

import dataclasses
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from warden.campaign import unit as units
from warden.planted import hunt as hunting
from warden.planted import hunt_all as hunting_all
from warden.planted.bug import parse
from warden.planted.hunt import Outcome, hunt, judge, one_target
from warden.planted.seeds import seeds
from warden.target.discover import Target

BUG = parse("jsonaf", "b", "Target: sequence/json_text.ml/parse\nMessage: \"lost\"\n")
TARGET = Target(BUG.key, "fuzz_x", "x.ml:1", False, 1)
WITH, WITHOUT = (Path("/with"), TARGET), (Path("/without"), TARGET)


@pytest.mark.parametrize("planted,clean,expected", [
    ((False, '("lost" 1)'), (True, ""), None),
    ((False, '("lost" 1)'), (False, '("lost" 1)'), "also fails without"),
    ((False, '("other" 1)'), (True, ""), "another failure"),
    ((True, '("lost" 1)'), (True, ""), "does not replay"),
])
def test_judge(monkeypatch, planted, clean, expected):
    monkeypatch.setattr(hunting, "replay", lambda path, *_: planted if path == WITH[0] else clean)
    problem = judge(BUG, WITH, WITHOUT, Path("crash"))
    assert problem is None if expected is None else expected in problem


def test_a_broken_hunt_is_repeated(monkeypatch):
    """But not one whose target is missing. The other bugs have their outcomes either way."""
    away, tried = subprocess.CalledProcessError(1, "systemctl"), []
    answers = {"once": [away, Outcome(True, 1, "crash")], "always": [away, away], "wrong": [ValueError("no target")],
               "fine": [Outcome(False, 1, "no crash")]}

    def hunt(_, bug, *__):
        tried.append(bug.name)
        answer = answers[bug.name].pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(hunting_all, "hunt", hunt)
    monkeypatch.setattr(hunting_all, "seeds", lambda *_: Path("inputs"))
    monkeypatch.setattr(hunting_all, "one_target", lambda *_: TARGET)
    monkeypatch.setattr(hunting_all, "PAUSE", 0)
    found = [dataclasses.replace(BUG, name=name) for name in answers]
    built = {"jsonaf": Path("/without")} | {f"jsonaf/{name}": Path("/with") for name in answers}
    got = hunting_all.hunt_all(SimpleNamespace(cores=(1, 2)), found, built, 1)
    assert {n.removeprefix("jsonaf/"): (o.noticed, o.cut_short) for n, o in got.items()} == {
        "once": (True, False), "always": (False, True), "wrong": (False, False), "fine": (False, False)}
    assert sorted(tried) == ["always", "always", "fine", "once", "once", "wrong"]


def test_nothing_planted(box, package):
    """A fuzzer without a bug has nothing to notice, and is gone afterwards."""
    cpu = box.config.cores[0]
    target = one_target("jsonaf", package, BUG.key)
    inputs = seeds(box.config, "jsonaf", target, package, cpu, 5)
    assert len(list(inputs.iterdir())) > 10
    assert all(path.is_file() for path in inputs.iterdir())
    outcome = hunt(box.config, BUG, package, package, inputs, cpu, 8)
    assert not outcome.noticed
    assert outcome.detail == "no crash"
    assert outcome.seconds >= 8
    listed = units.systemctl("list-units", "--all", "--plain", "--no-legend", f"{box.config.unit_prefix}-*")
    assert listed.strip() == ""
