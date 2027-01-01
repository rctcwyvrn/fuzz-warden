"""Only the right failure, and only with the bug, may count as noticed."""

from pathlib import Path

import pytest

from warden.campaign import unit as units
from warden.planted import hunt as hunting
from warden.planted.bug import parse
from warden.planted.hunt import hunt, judge, one_target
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
