"""One cause, one group, whatever the inputs hold."""

import hashlib
import itertools
import os
from pathlib import Path

import pytest

from warden.cli.crashes import crashes
from warden.crashes import error as reading
from warden.crashes import examine as examining
from warden.crashes.error import error_of
from warden.crashes.examine import Verdict, judge
from warden.crashes.group import add, groups
from warden.crashes.reached import functions_in, reached
from warden.crashes.saved import Saved, saved
from warden.crashes.shrink import shrink
from warden.rotation.lease import directory
from warden.store.schema import open_store

MARKER = b"\x5a\xa5"  # of dune-fuzz
# The second and third are the same.
INPUTS = [[b"a", b"x"], [b"a", b"y", b"z"], [b"a", b"y", b"z"], [b"b"]]


def report(error):
    return f'running FILE\n("Base_quickcheck.Test.run: test failed"\n (input (1 2))\n (error\n  {error}))'


@pytest.mark.parametrize("error,expected", [
    ('("Assert_failure lib/shop.ml:12:3" ("Raised by x" "Called from y"))', "Assert_failure lib/shop.ml:12:3"),
    ('(("a price is wrong" (what "of a pear") (position 3) (got "x y")) ("Raised at z"))',
     "a price is wrong: of a pear"),
    ('(("version 2 breaks a rule" "a second answer" (frame ((kind 4)))))', "version N breaks a rule: a second answer"),
    ('((Failure int_of_string) ("Raised by x y"))', "Failure: int_of_string"),
    ('("the total depends on the order"\n ("Raised at a"))', "the total depends on the order"),
])
def test_error(package, error, expected):
    assert error_of(package, report(error)) == expected


def test_error_without_report(package):
    assert error_of(package, "running FILE\nkilled by SIGSEGV") == "killed by SIGSEGV"
    assert error_of(package, "Fatal error: exception Stack_overflow\nmore 12") == "Fatal error: exception Stack_overflow"
    assert error_of(package, "") == "nothing was printed"


def test_error_that_cannot_be_read(tmp_path, monkeypatch):
    monkeypatch.setattr(reading, "sandbox", lambda command, _: command)  # It would not see this program.
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/fuzz").write_text("#!/bin/sh\necho no such option >&2; exit 2\n")
    (tmp_path / "bin/fuzz").chmod(0o755)
    with pytest.raises(RuntimeError, match="no such option"):
        error_of(tmp_path, "x")


def test_shrink():
    assert shrink(b"xxaxxbxx", None, lambda d: b"a" in d and b"b" in d, 5) == (b"ab", True)
    data = MARKER.join([b"head", b"one", b"two", b"three"])
    assert shrink(data, MARKER, lambda d: b"head" in d and b"two" in d, 5) == (MARKER.join([b"head", b"two"]), True)
    assert shrink(data, MARKER, lambda d: b"w" in d, 5) == (MARKER.join([b"w"]), True)
    assert shrink(data, MARKER, lambda d: True, 0) == (data, False)


def test_shrink_keeps_operations():
    data = MARKER.join([b"head", b"xay", b"b"])
    assert shrink(data, MARKER, lambda d: d.count(MARKER) == 2 and b"a" in d, 5)[0] == MARKER.join([b"", b"a", b""])


def crash(functions):
    return Verdict("crash", "e", frozenset(functions), b"".join(sorted(f.encode() for f in functions)))


def test_groups_in_any_order(tmp_path):
    conn = open_store(tmp_path)
    conn.execute("insert into builds values (1, 'p', 'c', '/s', 0)")
    conn.execute("insert into targets values (1, 1, 'k', 'f', 'l', 0, 0)")
    target = conn.execute("select * from targets").fetchone()
    # One store for all orders, as a new one takes longer than the test.
    conn.execute("pragma synchronous = off")
    for number, order in enumerate(itertools.permutations(["a b", "a c", "a", "d", "a d"])):
        in_this_order(conn, tmp_path / str(number), target, order)


def in_this_order(conn, state, target, order):
    conn.execute("delete from crashes")
    conn.execute("delete from crash_groups")
    for name in order:
        add(conn, state, Saved(target, Path("p"), b"x", name.replace(" ", "_"), 0, False), crash(name.split()))
    found = groups(conn)
    assert {g["functions"] for g in found} == {"a", "d"}
    assert sum(g["n"] for g in found) == 5
    kept = {p.name: len(list(p.iterdir())) for p in (state / "crashes").iterdir()}
    assert {str(g["id"]): g["n"] for g in found} == {name: n for name, n in kept.items() if n}


def test_functions():
    lcov = ("SF:/nix/store/x/share/coverage/source/lib/a.ml\nFN:1,A.f\nFNDA:2,A.f\nFNDA:0,A.g\nend_of_record\n"
            "SF:/nix/store/x/share/coverage/source/sequence/h.ml\nFNDA:1,H.f\nend_of_record\n"
            "SF:dependencies/base/src/list.ml\nFNDA:1,Base.f\nend_of_record\n")
    assert functions_in(lcov, {"sequence", "dependencies"}) == {"lib/a.ml A.f"}


@pytest.mark.parametrize("errors,hang,kind", [
    (["e", "e", "e"], False, "crash"), (["e", None, "e"], False, "unstable"), (["e", "e", "f"], False, "unstable"),
    ([None, None, None], False, "unstable"), ([None], True, "fine"), (["e", "e", "e"], True, "crash"),
])
def test_judge(errors, hang, kind):
    runs = iter(errors)
    verdict = judge(lambda d: next(runs, "other"), lambda d: frozenset({"f"}), None, b"ab", hang)
    assert verdict.kind == kind
    assert bool(verdict.functions) == (kind == "crash")


def test_groups(box, package, monkeypatch):
    """With a real fuzzer and real coverage, but made-up failures: any input with an a fails."""
    target = next(t for t in box.conn.execute("select * from targets").fetchall() if t["key"].endswith("/parse"))
    home = directory(box.config, str(package), target["key"]) / "out/plain/crashes"
    home.mkdir(parents=True)
    for number, data in enumerate([MARKER.join(parts) for parts in INPUTS]):
        (home / f"id:{number:06}").write_bytes(data)

    def replay(store_path, fuzzer, location, file):
        fails = b"a" in Path(file).read_bytes()
        return not fails, report('("lost" 1)') if fails else ""

    monkeypatch.setattr(examining, "replay", replay)
    before = os.sched_getaffinity(0)
    try:
        said = crashes(box.config, 1)
        assert said.startswith("3 examined, 0 could not be, 0 left")
        assert crashes(box.config, 1).startswith("0 examined, 0 could not be, 0 left")
    finally:
        os.sched_setaffinity(0, before)
    found = {g["kind"]: g for g in groups(box.conn)}
    assert {kind: g["n"] for kind, g in found.items()} == {"crash": 2, "unstable": 1}
    assert found["crash"]["functions"]
    kept = list((box.config.state / "crashes" / str(found["crash"]["id"])).iterdir())
    assert {p.read_bytes() for p in kept} == {b"a"}
    assert hashlib.sha256(b"a" + MARKER + b"x").hexdigest()[:16] in {p.name for p in kept}
    assert saved(box.conn, box.config) == []
    assert reached(package, target["fuzzer"], target["location"], b"a")
