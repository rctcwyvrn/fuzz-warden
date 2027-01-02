import subprocess
from pathlib import Path

import pytest

from warden.build.build import commit_of
from warden.campaign import stop as stopping
from warden.campaign import unit as units
from warden.campaign.stats import read_stats
from warden.config import load
from warden.planted.bug import parse
from warden.rotation.score import OVERDUE, History, score
from warden.target.discover import discover
from warden.target.identity import keys
from warden.target.identity import test_name as name_of

SOURCE = '''let helper = 1

let%test_unit "parse" =
  Quickcheck.test
let%expect_test _ =
  ()
let%quick_test prop_x (x : int) =
let%test_unit ("a \\"quoted\\" one" [@tags "x"]) =
'''


def statuses(monkeypatch, *left):
    """What systemctl exits with, one after the other. Returns those that are left."""
    left = list(left)

    def run(args, *, check, **_):
        done = subprocess.CompletedProcess(args, left.pop(0), "answer", "")
        if check:
            done.check_returncode()
        return done
    monkeypatch.setattr(units.subprocess, "run", run)
    monkeypatch.setattr(units.time, "sleep", lambda _: None)
    return left


def test_systemd_is_asked_again(monkeypatch):
    left = statuses(monkeypatch, 1, 1, 0, 0)
    assert units.query("show") == "answer" and left == [0]
    monkeypatch.setattr(units, "PATIENCE", 0)
    statuses(monkeypatch, 1)
    with pytest.raises(subprocess.CalledProcessError):
        units.query("show")


@pytest.mark.parametrize("given,unused", [((1, 0, 9), [9]), ((5, 9), [9]), ((0, 9), [9])])
def test_stop_is_asked_again(monkeypatch, given, unused):
    """Unless there is no such unit."""
    monkeypatch.setattr(stopping, "ask", lambda _: False)
    left = statuses(monkeypatch, *given)
    stopping.stop("w-1.service", "w")
    assert left == unused


def test_names():
    assert name_of(SOURCE, 1) is None
    assert name_of(SOURCE, 3) == name_of(SOURCE, 4) == "parse"
    assert name_of(SOURCE, 5) is None
    assert name_of(SOURCE, 7) == "prop_x"
    assert name_of(SOURCE, 8) == 'a \\"quoted\\" one'


def test_keys_survive_edits_above():
    before = keys("p", [("a.ml:12", "x"), ("a.ml:30", "y")])
    assert before == keys("p", [("a.ml:112", "x"), ("a.ml:130", "y")]) == ["p/a.ml/x", "p/a.ml/y"]
    assert keys("p", [("a.ml:12#2", "x"), ("a.ml:12", "x")]) == ["p/a.ml/x~2", "p/a.ml/x"]
    assert keys("p", [("a.ml:9#10", None), ("a.ml:9#2", None)]) == ["p/a.ml/unnamed~2", "p/a.ml/unnamed"]


def history(**changes):
    return History(**({"weight": 1.0, "hours_since": 2.0, "new_edges": 10, "cpu_hours": 2.0, "running": 0} | changes))


def test_score():
    base = score(history(), 24)
    assert score(history(new_edges=100), 24) > base
    assert score(history(hours_since=9.0), 24) > base
    assert score(history(running=1), 24) < base
    assert score(history(hours_since=None), 24) > base
    assert score(history(hours_since=25.0, new_edges=0), 24) > OVERDUE
    assert score(history(hours_since=25.0, weight=0.1), 24) < OVERDUE


def test_half_written_stats(tmp_path):
    (tmp_path / "s").write_text("fuzzer_pid : 12\nexecs_d")
    assert read_stats(tmp_path / "s") == {} == read_stats(tmp_path / "none")


def test_discover(package):
    found = {t.key: t for t in discover("jsonaf", package)}
    assert set(found) == {"jsonaf/sequence/json_text.ml/parse", "jsonaf/sequence/json_text.ml/valid"}
    assert all(t.map_size == 53175 for t in found.values())


def test_package_settings(tmp_path):
    text = (Path(__file__).parent.parent / "warden.toml").read_text()
    (tmp_path / "w.toml").write_text(text + '[packages.a]\nenvironment = { X = "1" }\n')
    assert load(tmp_path / "w.toml").packages["a"].environment == {"X": "1"}
    (tmp_path / "w.toml").write_text(text + '[packages.a]\nenviroment = { X = "1" }\n')
    with pytest.raises(ValueError):
        load(tmp_path / "w.toml")
    (tmp_path / "w.toml").write_text(text + '[packages.a]\nwithout = ["stat"]\n')
    with pytest.raises(ValueError):
        load(tmp_path / "w.toml")


def test_config_and_commit():
    config = load(Path(__file__).parent.parent / "warden.toml")
    assert config.variants["values"].args == ("-r0",)
    assert config.packages["h2"].args == ("-t", "200")
    here = subprocess.run(["git", "-C", config.source, "rev-parse", "main"], capture_output=True, text=True, check=True)
    assert commit_of(config.source, "main") == here.stdout.strip()


def test_planted_header():
    diff = "\n--- a/x.ml\n+++ b/x.ml\n+Target: not this\n"
    bug = parse("p", "b", "Wrong.\n\nTarget: d/x.ml/a test\nMessage: lost.*\\(call\n" + diff)
    assert bug.key == "p/d/x.ml/a test"
    assert bug.message.search("is lost\n (call 1)") and not bug.message.search("lost")
    for header in ("Target: a\n", "Message: a\n", "Target: a\nTarget: b\nMessage: c\n"):
        with pytest.raises(ValueError):
            parse("p", "b", header + diff)
