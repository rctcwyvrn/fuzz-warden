"""Only what a package says about itself may tell warden which fuzzer it is."""

import json
import time
from pathlib import Path

import pytest

from warden.build.register import register
from warden.cli.status import status
from warden.gate.measure import ignored
from warden.planted import replay
from warden.report.report import can_show
from warden.rotation.candidates import candidates
from warden.target.discover import discover
from warden.target.manifest import NoManifest, manifest

SMALL = {"interface": 1, "language": "Haskell", "aflplusplus": "/nix/store/x/bin", "abilities": [], "harness": ["tests"], "general": [],
         "targets": [{"name": "a.b", "program": "p", "location": "a.b", "map_size": 9, "operations": False}]}


def made(place: Path, **changes) -> Path:
    (place / "share/fuzz").mkdir(parents=True)
    (place / "share/fuzz/manifest.json").write_text(json.dumps(SMALL | changes))
    return place


def test_discover(package):
    found = {t.key: t for t in discover("jsonaf", package)}
    assert set(found) == {"jsonaf/sequence/json_text.ml/parse", "jsonaf/sequence/json_text.ml/valid"}
    assert all(t.map_size == 53175 for t in found.values())
    about = manifest(package)
    assert about.separator == b"\x5a\xa5" and Path(about.mutator).is_file() and (about.aflplusplus / "afl-showmap").is_file()
    assert about.harness == {"sequence"} and "core" in about.general and about.abilities == {"state", "values"}


@pytest.mark.parametrize("changes", [
    {"interface": 2}, {"targets": SMALL["targets"] * 2}, {"targets": [SMALL["targets"][0] | {"operations": True}]}])
def test_refused(tmp_path, changes):
    assert manifest(made(tmp_path / "good")).separator is None
    with pytest.raises(NoManifest):
        manifest(made(tmp_path / "bad", **changes))
    with pytest.raises(NoManifest):
        manifest(tmp_path / "none")


def test_a_change_cannot_count_its_own_code(tmp_path):
    old, new = made(tmp_path / "old"), made(tmp_path / "new", harness=[], general=["x"])
    assert ignored(old, new).harness == {"tests"} and ignored(old, new).general == {"x"}


@pytest.mark.parametrize("itself", [True, False])
def test_who_limits_memory(tmp_path, monkeypatch, itself):
    """AddressSanitizer cannot start with a limit of address space."""
    monkeypatch.setattr(replay, "sandbox", lambda *_: ["bash", "-c", "ulimit -v"])
    package = made(tmp_path / "package", **({"limits_memory": True} if itself else {}))
    passes, output = replay.replay(package, "p", "a.b", tmp_path / "input")
    assert passes and output.strip() == ("unlimited" if itself else str(replay.MEMORY >> 10))


def variants(box) -> set[str]:
    return {c.variant for c in candidates(box.conn, box.config, time.time())}


def test_only_what_it_can(box, tmp_path):
    """A fuzzer without value profiling gets no such variant, and a build without a manifest gets nothing."""
    assert variants(box) == set(box.config.variants)
    register(box.conn, "jsonaf", "1" * 40, made(tmp_path / "plain"))
    assert variants(box) == {name for name, v in box.config.variants.items() if not {"-J", "-r0"} & set(v.args)} != set()
    box.conn.execute("update builds set store_path = ?", (str(tmp_path / "none"),))
    assert variants(box) == set() and "its build has no manifest" in status(box.config)


def test_reports_are_for_one_language(box, tmp_path):
    assert can_show(box.conn, "jsonaf") and can_show(box.conn, "never built")
    register(box.conn, "jsonaf", "1" * 40, made(tmp_path / "haskell"))
    assert not can_show(box.conn, "jsonaf")
