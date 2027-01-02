"""What the gate lets through."""

import dataclasses
import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from warden.build import nix as running
from warden.campaign.cores import Cores
from warden.campaign.short import short
from warden.config import Package
from warden.gate import elsewhere
from warden.gate import gate as gating
from warden.gate.affected import affected
from warden.gate.bugs import Judgement, judge
from warden.gate.change import Changed, changed, forbidden, problems
from warden.gate.compare import Comparison, compare
from warden.gate.elsewhere import anywhere
from warden.gate.gate import conclude
from warden.gate.measure import Ignored, Measurement, branches_in, measure
from warden.gate.probe import probe
from warden.planted.bug import Bug
from warden.planted.hunt import Outcome
from warden.target.discover import discover


@pytest.mark.parametrize("path,status,mode,allowed", [
    ("harnesses/rpc/model.ml", "M", "100644", True),
    ("harnesses/rpc/old.ml", "D", "000000", True),
    ("harnesses/rpc/link.ml", "A", "120000", False),
    ("harnesses/rpc/run.sh", "A", "100755", False),
    ("harnesses/rpc", "A", "160000", False),
    ("shared/fragment.ml", "M", "100644", True),
    ("patches/a.patch", "A", "100644", True),
    ("packages/rpc.nix", "M", "100644", True),
    ("packages/rpc.nix", "D", "000000", False),
    ("planted/rpc/new.patch", "A", "100644", True),
    ("planted/rpc/old.patch", "M", "100644", False),
    ("planted/rpc/old.patch", "D", "000000", False),
    ("planted/README.md", "M", "100644", True),
    ("planted/README.md", "D", "000000", False),
    ("flake.nix", "M", "100644", False),
    ("flake.lock", "M", "100644", False),
    ("CLAUDE.md", "M", "100644", False),
    (".claude/settings.json", "A", "100644", False),
    ("harnesses/CLAUDE.md", "A", "100644", False),
])
def test_forbidden(path, status, mode, allowed):
    assert (forbidden(Changed(path, status, mode)) is None) == allowed


def test_changed(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit():
        git("add", "-A")
        git("commit", "-qm", "x")
        return git("rev-parse", "HEAD")

    git("init", "-q")
    for name in ("planted/a/b.patch", "harnesses/a/mit leerzeichen é.ml"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(name * 20)
    base = commit()
    assert problems(changed(tmp_path, base, base)) == ["nothing was changed"]
    (tmp_path / "harnesses/a/mit leerzeichen é.ml").write_text("x")
    good = commit()
    assert problems(changed(tmp_path, base, good)) == []
    git("mv", "planted/a/b.patch", "planted/a/c.patch")
    os.symlink("/etc/passwd", tmp_path / "harnesses/a/link")
    found = problems(changed(tmp_path, good, commit()))
    assert [f.split(":")[0] for f in found] == ["harnesses/a/link", "planted/a/b.patch"]


def test_cores():
    cores = Cores([7])
    with pytest.raises(KeyError), cores.one():
        raise KeyError
    with cores.one() as cpu:
        assert cpu == 7


def test_affected():
    assert affected({"a": "1", "b": "1", "gone": "1"}, {"a": "1", "b": "2", "c": "1"}) == {"b", "c"}


def test_probe(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    commits = []
    for number in "12":
        for name in ("harnesses/a/x.ml", f"planted/a/{number}.patch"):
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).write_text(number)
        git("add", "-A")
        git("commit", "-qm", number)
        commits.append(git("rev-parse", "HEAD"))
    made = probe(tmp_path, *commits)
    assert git("show", f"{made}:harnesses/a/x.ml") == "1"
    assert git("ls-tree", "-r", "--name-only", made, "planted/").split() == ["planted/a/1.patch", "planted/a/2.patch"]
    assert git("status", "--porcelain") == "" and git("rev-parse", "HEAD") == commits[1]


def test_probe_while_main_is_checked_out(tmp_path):
    """The agent's branch has other planted files than main, once something was merged."""
    def git(*args):
        return subprocess.run(["git", "-C", tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(text):
        (tmp_path / "planted").mkdir(exist_ok=True)
        (tmp_path / "planted/README.md").write_text(text)
        git("add", "-A")
        git("commit", "-qm", text)
        return git("rev-parse", "HEAD")
    git("init", "-q", "-b", "main")
    commit("main")
    git("checkout", "-q", "-b", "agent")
    base, head = commit("merged"), commit("new")
    git("checkout", "-q", "main")
    assert git("show", f"{probe(tmp_path, base, head)}:planted/README.md") == "new"
    assert git("status", "--porcelain") == "" and (tmp_path / "planted/README.md").read_text() == "main"


def test_skipped_targets_do_not_count(monkeypatch, tmp_path):
    there = {"old": ("a", "nothing", "gone"), "new": ("a", "nothing")}
    monkeypatch.setattr(gating, "discover", lambda _, path: [SimpleNamespace(key=f"toy/f.ml/{name}") for name in there[path.name]])
    monkeypatch.setattr(gating, "ignored", lambda *_, **__: None)
    monkeypatch.setattr(gating, "measure", lambda config, package, target, *_: made("" if target.key.endswith("nothing") else "ab"))

    def found(*skip):
        config = SimpleNamespace(state=tmp_path, cores=(0,), packages={"toy": Package(skip=skip)})
        return [p for c in gating.compare_package(config, "toy", Path("old"), Path("new"), 1) for p in c.problems]
    gone, empty = "toy/f.ml/gone: this target is gone", "toy/f.ml/nothing: no input reaches the library"
    assert found() == [gone, empty]
    assert found("f.ml/nothing", "f.ml/gone") == [gone]


def test_branches():
    def file(name, hits):
        return f"SF:{name}\nBRDA:3,0,1,{hits}\nBRDA:4,0,2,0\nBRDA:5,0,3,-\nend_of_record\n"
    lcov = (file("/nix/store/x/share/coverage/source/src/a.ml", 2) + file("/nix/store/x/share/coverage/source/sequence/h.ml", 2)
            + file("/nix/store/x/share/coverage/source/src/stand_in.ml", 2) + file("dependencies/base/src/list.ml", 9) + file("dependencies/angstrom/lib/angstrom.ml", 1))
    assert branches_in(lcov, Ignored(frozenset({"sequence"}), frozenset({"base"}), frozenset({"src/stand_in.ml"}))) == {
        "src/a.ml:3,0,1", "dependencies/angstrom/lib/angstrom.ml:3,0,1"}


def made(branches, speed=100.0, errors=()):
    return Measurement(speed, frozenset(branches), {e: Path(e) for e in errors})


def test_compare():
    got = compare("t", [made("abx"), made("aby")], [made("acx"), made("acz")])
    assert (got.problems, got.gained, got.lost) == ([], {"c"}, {"b"})
    assert compare("t", [], [made("ab"), made("bc")]).gained == {"b"}
    assert "reaches" in compare("t", [made("a")], [made("")]).problems[0]
    assert compare("t", [made("a", 100)], [made("a", 51)]).problems == []
    assert "runs per second" in compare("t", [made("a", 100)], [made("a", 49)]).problems[0]
    assert compare("t", [made("a", errors=["e"])], [made("a", errors=["e"])]).problems == []
    assert "as it is" in compare("t", [made("a")], [made("a"), made("a", errors=["e"])]).problems[0]


def bug(name, package="p"):
    return Bug(package, name, "t", re.compile("x"))


def hunts(*rounds):
    """Each call takes the next set of names that are noticed, and the last one from then on."""
    left = list(rounds)
    def hunt(found):
        noticed = left.pop(0) if len(left) > 1 else left[0]
        return {f"{b.package}/{b.name}": Outcome(b.name in noticed, 1, "no crash") for b in found}
    return hunt


@pytest.mark.parametrize("new,old,same,expected", [
    (hunts("ab"), hunts("a"), False, ([], ["p/b"], ["p/b"])),  # better
    (hunts("ab"), hunts("ab"), False, ([], ["p/b"], [])),  # armed, and no better
    (hunts("b"), hunts("a"), False, (["p/a is no longer"], ["p/b"], ["p/b"])),  # lost
    (hunts("b", "a"), hunts("a"), False, ([], ["p/b"], ["p/b"])),  # unlucky once
    (hunts("b"), hunts(""), False, ([], ["p/b"], ["p/b"])),  # the old one never noticed it
    (hunts("a"), hunts("a"), False, (["p/b is not noticed"], [], [])),  # unarmed
    (hunts("b"), hunts("a"), True, ([], ["p/b"], [])),  # the same harness
])
def test_judge_bugs(new, old, same, expected):
    got = judge([bug("a")], [bug("a"), bug("b")], with_new=new, with_old=old, anywhere=old, same=lambda _: same)
    assert len(got.problems) == len(expected[0]) and all(e in g for e, g in zip(expected[0], got.problems))
    assert (got.armed, got.better) == expected[1:]


def test_judge_when_the_old_harness_could_not_be_tried():
    """It may have noticed the bug, so that speaks against the change, but is no reason to revert one."""
    def broken(found):
        return {f"{b.package}/{b.name}": Outcome(False, 0, "systemd is away", cut_short=True) for b in found}

    def ask(new, **more):
        return judge([bug("a")], [bug("a"), bug("b")], with_new=new, with_old=broken, anywhere=broken, same=lambda _: False, **more)
    assert ask(hunts("ab")) == Judgement([], ["p/b"], [])
    [problem] = ask(hunts("b")).problems
    assert "could not be tried: systemd is away" in problem
    assert ask(hunts("b"), only_problems=True).problems == []


def test_conclude():
    none, few, many = (Comparison([], frozenset(b), frozenset()) for b in ("", "ab", "abc"))
    nothing = Judgement([], [], [])
    assert not conclude([none], nothing, lambda _: False).passes
    assert not conclude([few], nothing, lambda _: False).passes
    assert conclude([many], nothing, lambda _: False).passes
    assert not conclude([many, Comparison(["bad"], frozenset(), frozenset())], nothing, lambda _: False).passes
    assert not conclude([many], Judgement(["bad"], ["p/a"], ["p/a"]), lambda _: False).passes
    assert conclude([none], Judgement([], ["p/a"], ["p/a"]), lambda _: False).passes
    assert not conclude([none], Judgement([], ["p/a"], []), lambda _: False).passes
    assert conclude([], Judgement([], ["p/a"], []), lambda _: True).passes


def test_measure(box, package):
    target = discover("jsonaf", package)[0]
    got = measure(box.config, "jsonaf", target, package, box.config.state / "m", box.config.cores[0], 12)
    assert got.speed > 100 and len(got.branches) > 50 and got.errors == {}
    assert not any(b.startswith("sequence/") for b in got.branches)


def test_short_has_the_last_stats(box, package):
    """It writes them every 10 seconds, and once more at the end."""
    target = discover("jsonaf", package)[0]
    stats = short(box.config, "jsonaf", target, package, box.config.state / "s", box.config.cores[0], 16)
    assert int(stats["run_time"]) >= 13


def test_nix_is_busy(monkeypatch):
    def answers(*errors):
        left = [subprocess.CompletedProcess([], int(bool(e)), "", e) for e in errors]
        monkeypatch.setattr(running.subprocess, "run", lambda *_, **__: left.pop(0))
        return left
    monkeypatch.setattr(running.time, "sleep", lambda _: None)
    busy = "error: SQLite database '/x' is busy"
    assert answers(busy, busy, "") and running.nix("build").returncode == 0
    left = answers("error: a type", "")
    assert running.nix("build").returncode == 1 and len(left) == 1


def test_a_copy_is_nothing_new(box, package, monkeypatch):
    """A new target counts only for what no old one reached."""
    old = discover("jsonaf", package)
    copy = dataclasses.replace(old[0], key="jsonaf/copy")
    monkeypatch.setattr(gating, "discover", lambda _, path: old if path == "old" else [*old, copy])
    monkeypatch.setattr(gating, "ignored", lambda *_, **__: None)
    monkeypatch.setattr(gating, "measure", lambda _, __, target, path, *___: Measurement(
        1, frozenset({"a", "b", "c", "d"} if path == "old" or target is not copy else {"a", "b", "c", "e"}), {}))
    assert {b for c in gating.compare_package(box.config, "jsonaf", "old", "new", 1) for b in c.gained} == {"e"}


def test_own_files_are_no_gain(monkeypatch, tmp_path):
    """Those of the old build and of the new one, each found in its own commit."""
    places = {("base", "old"): {"src/before.ml"}, ("head", "new"): {"src/now.ml"}}
    monkeypatch.setattr(gating.change, "changed", lambda *_: [Changed("harnesses/toy/a.ml", "M", "100644")])
    monkeypatch.setattr(gating, "derivations", lambda _, commit: {"toy": commit})
    monkeypatch.setattr(gating, "bugs", lambda *_: [])
    monkeypatch.setattr(gating, "attempt", lambda _, commit, *__: SimpleNamespace(path=Path({"base": "old", "head": "new"}[commit])))
    monkeypatch.setattr(gating, "own", lambda _, commit, path: frozenset(places[commit, str(path)]))
    monkeypatch.setattr(gating, "discover", lambda *_: [SimpleNamespace(key="toy/t")])
    monkeypatch.setattr(gating, "ignored", lambda *_, files: Ignored(frozenset(), frozenset(), files))

    def measured(files):
        def measure(config, package, target, path, home, cpu, seconds, leave_out):
            lcov = "".join(f"SF:{f}\nBRDA:{n},0,0,1\n" for f in ["src/library.ml", *(files if str(path) == "new" else [])] for n in range(4))
            return made(branches_in(lcov, leave_out))
        return measure
    config = SimpleNamespace(source=None, state=tmp_path, cores=(0,), packages={"toy": Package()})
    monkeypatch.setattr(gating, "measure", measured(["src/before.ml", "src/now.ml"]))
    assert "makes nothing better" in str(gating.gate(config, "base", "head"))
    monkeypatch.setattr(gating, "measure", measured(["src/more.ml"]))
    assert gating.gate(config, "base", "head").passes


def test_anywhere(monkeypatch):
    targets = [type("T", (), {"key": f"p/{n}"}) for n in "xyz"]
    hunted = []
    def hunt_all(_, found, *__):
        hunted.append([(b.name, b.key) for b in found])
        return {f"{b.package}/{b.name}": Outcome(b.name == "b" and b.key == "p/y", 1, "") for b in found}
    monkeypatch.setattr(elsewhere, "discover", lambda *_: targets)
    monkeypatch.setattr(elsewhere, "hunt_all", hunt_all)
    got = anywhere(None, [bug("a"), bug("b")], {"p": "old"}, 1)
    assert not got["p/a"].noticed and got["p/b"].noticed
    assert hunted == [[("a", "p/x"), ("b", "p/x")], [("a", "p/y"), ("b", "p/y")], [("a", "p/z")]]


def test_anywhere_remembers_what_was_cut_short(monkeypatch):
    """A later target that misses the bug does not make up for it, and one that notices it does."""
    targets = [type("T", (), {"key": f"p/{n}"}) for n in "xy"]
    def hunt_all(_, found, *__):
        return {f"p/{b.name}": Outcome(b.name == "b" and b.key == "p/y", 1, b.key, cut_short=b.key == "p/x") for b in found}
    monkeypatch.setattr(elsewhere, "discover", lambda *_: targets)
    monkeypatch.setattr(elsewhere, "hunt_all", hunt_all)
    got = anywhere(None, [bug("a"), bug("b")], {"p": "old"}, 1)
    assert got["p/a"].cut_short and got["p/a"].detail == "p/x"
    assert got["p/b"].noticed and not got["p/b"].cut_short
