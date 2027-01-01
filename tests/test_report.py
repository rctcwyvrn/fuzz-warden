"""A report says only what was measured. The bug here is made up: nothing promises it."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_agents import says, state  # noqa: F401  A fixture.
from test_develop import harnesses  # noqa: F401  A fixture.

from warden.loop.turn import turn
from warden.report import layout
from warden.report.check import Ran, Verdict, compare_tests
from warden.report.desk import Desk
from warden.report.report import heading, place, queue
from warden.report.tests import needs
from warden.work import findings, jobs

PROGRAM = """let () =
  let text = Jsonaf.to_string `Null in
  print_endline text;
  if text <> "%s" then exit 1
"""


def test_names():
    assert layout.checked("core_unix.filename_unix")
    for wrong in ("a) (x", "", "../x", "a b", "A", "a\n", 'a"', "${x}"):
        with pytest.raises(ValueError):
            layout.checked(wrong)


def test_difference(tmp_path):
    old, new = tmp_path / "original", tmp_path / "desk/source"
    for place_ in (old, new):
        (place_ / "src").mkdir(parents=True)
        (place_ / "src/a.ml").write_text("let x = 1\n")
    assert layout.difference(old, new) == ""
    (new / "src/a.ml").write_text("let x = 2\n")
    (new / "src/b.ml").write_text("let y = 3\n")
    subprocess.run(["patch", "-p1"], cwd=old, input=layout.difference(old, new), text=True, check=True, capture_output=True)
    assert (old / "src/a.ml").read_text() == "let x = 2\n" and (old / "src/b.ml").read_text() == "let y = 3\n"
    with pytest.raises(ValueError, match="no patch"):
        layout.difference(old, tmp_path / "missing")


def test_needs(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/dune").write_text("(library (name a) (libraries base))")
    (tmp_path / "src/a.ml").write_text("let x = 1")
    assert needs(tmp_path) is None
    (tmp_path / "test").mkdir()
    (tmp_path / "test/dune").write_text("(library\n (name t)\n (libraries core core_unix.filename_unix a)\n (preprocess (pps ppx_jane -flag)))")
    (tmp_path / "test/t.ml").write_text('let%expect_test "x" = ()')
    assert needs(tmp_path) == ["a", "core", "core_unix", "ppx_jane"]


def test_compare_tests():
    good, bad = Ran((0,), ""), Ran((1,), "why")
    assert "nothing" in compare_tests(bad, bad)[0] and not compare_tests(bad, good)[1]
    half = Ran((1, 0), "")
    assert not compare_tests(half, half)[1] and compare_tests(half, Ran((1, 1), "why"))[1] and not compare_tests(half, Ran((0, 0), ""))[1]
    assert compare_tests(good, good)[1] == "" and "why" in compare_tests(good, bad)[1]


def test_heading():
    bad, good = Ran((1, 1, 1), ""), Ran((0, 0, 0), "")
    assert "NOT CHECKED" in heading("t", None) and "nix run" not in heading("t", None)
    fixed = heading("t", Verdict(True, bad, good, "they pass"))
    assert ".#fixed" in fixed and "they pass" in fixed
    for without in (Verdict(True, bad), Verdict(True, bad, bad, "", "still fails")):
        assert "There is no fix" in heading("t", without) and ".#fixed" not in heading("t", without)


def test_desk(harnesses, tmp_path):  # noqa: F811
    _, config, base = harnesses
    desk = Desk(config.source, base, tmp_path / "home")
    desk.files.mkdir(parents=True)
    with pytest.raises(ValueError, match="source"):
        desk.check(["jsonaf"])
    desk.source("jsonaf")
    assert "expect_test_helpers_core" in needs(tmp_path / "home/original")
    (desk.files / "repro.ml").write_text("let () = nonsense\n")
    with pytest.raises(ValueError, match="Unbound value nonsense"):
        desk.check(["jsonaf"])
    (desk.files / "repro.ml").write_text(PROGRAM % "null")
    assert not desk.verdict(["jsonaf"]).shown
    (desk.files / "repro.ml").write_text(PROGRAM % "nil")
    verdict = desk.verdict(["jsonaf"])
    assert verdict.shown and not verdict.fixed and verdict.before.statuses == (1, 1, 1) and "null" in verdict.before.output

    def change(old, new):
        files = [p for top in ("src", "kernel") for p in (desk.files / "source" / top).rglob("*.ml") if old in p.read_text()]
        assert files
        for path in files:
            path.write_text(path.read_text().replace(old, new))
    change('"null"', '"nil"')
    verdict = desk.verdict(["jsonaf"])
    assert verdict.fixed and verdict.after.statuses == (0, 0, 0) and "they pass" in verdict.tests, str(verdict)
    change("parse error", "no")  # One of the library's tests expects it.
    verdict = desk.verdict(["jsonaf"])
    assert verdict.after.statuses == (0, 0, 0) and not verdict.fixed and "fail with it" in verdict.tests, str(verdict)
    shutil.rmtree(desk.files / "source")
    shutil.copytree(tmp_path / "home/original", desk.files / "source")
    (desk.files / "source/src/more.ml").write_text("let harmless = ()\n")
    verdict = desk.verdict(["jsonaf"])
    assert "still fails" in verdict.wrong and verdict.shown


def test_report(state, tmp_path):  # noqa: F811
    settings, config, base, conn = state
    jobs.add(conn, "triage", "jsonaf", "s", "g", "e")
    job = conn.execute("select * from jobs").fetchone()
    jobs.end(conn, jobs.begin(conn)[1], "succeeded", "r")
    number = findings.add(conn, job, base, None, "library", "null is not nil", "text")
    queue(conn, "jsonaf", number)
    answer = {"outcome": "shown", "libraries": ["jsonaf"], "summary": "s"}

    def writes(expected):
        (tmp_path / "repro").write_text(PROGRAM % expected)
        # The stand-in calls no tool, so the library is fetched for it.
        home = config.state / "attempts" / str(conn.execute("select max(id) from attempts").fetchone()[0] + 1)
        prepare = (f"cp {tmp_path}/repro repro.ml; echo words > README.md\n"
                   f"python3 -c 'from pathlib import Path; from warden.report.desk import Desk;"
                   f" Desk(Path(\"{config.source}\"), \"{base}\", Path(\"{home}\")).source(\"jsonaf\")'")
        return says(tmp_path, f"export PYTHONPATH={Path.cwd()}\n{prepare}", structured_output=answer)
    assert turn(conn, config, settings, writes("null")).startswith("failed")
    assert not place(config, number).exists() and "# null is not nil" in (tmp_path / "task").read_text()
    assert turn(conn, config, settings, writes("nil")).startswith("succeeded")
    kept = place(config, number)
    assert sorted(p.name for p in kept.iterdir()) == ["README.md", "about.json", "flake.lock", "flake.nix", "nix", "repro"]
    readme = (kept / "README.md").read_text()
    assert readme.startswith("# null is not nil") and "3 times out of 3" in readme and readme.endswith("words\n")
    about = json.loads((kept / "about.json").read_text())
    assert about["library"] == "jsonaf" and about["libraries"] == ["jsonaf"] and "core" in about["tests"]
