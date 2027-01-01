"""The directory that shows a bug. All but the program and the fix is ours."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from warden.develop.tree import export

NAME = re.compile(r"[a-z][a-z0-9_-]*(\.[a-z][a-z0-9_-]*)*")
TEMPLATE = Path(__file__).with_name("flake.nix.in")
DUNE = "(executable\n (name repro)\n (libraries {}))\n"


def checked(name: str) -> str:
    """These end up in files that nix and dune read."""
    if not NAME.fullmatch(name):
        raise ValueError(f"not the name of a library: {name!r}")
    return name


def start(source: Path, commit: str, directory: Path, library: str) -> None:
    """A new directory, with the package sets of the harness repository at that commit."""
    shutil.rmtree(directory, ignore_errors=True)
    exported = directory.with_name(directory.name + "-from")
    shutil.rmtree(exported, ignore_errors=True)
    export(source, commit, exported)
    try:
        if not (exported / "nix/stock.nix").is_file():
            raise ValueError("the harness repository has no nix/stock.nix, which describes the libraries without patches")
        directory.mkdir(parents=True)
        shutil.copytree(exported / "nix", directory / "nix")
        lock = json.loads((exported / "flake.lock").read_text())
        (directory / "flake.lock").write_text(json.dumps(lock, indent=2) + "\n")
    finally:
        shutil.rmtree(exported)
    original = lock["nodes"]["dune-fuzz"]["original"]
    attributes = "{ " + " ".join(f"{key} = {json.dumps(value)};" for key, value in original.items()) + " }"
    (directory / "flake.nix").write_text(TEMPLATE.read_text().replace("@DUNE_FUZZ@", attributes))
    about(directory, library, [], None)


def about(directory: Path, library: str, libraries: list[str], tests: list[str] | None) -> None:
    """[tests] are the packages that the library's own tests need, or None if it has no tests."""
    facts = {"library": checked(library), "libraries": [checked(n) for n in libraries], "tests": tests and [checked(n) for n in tests]}
    (directory / "about.json").write_text(json.dumps({k: v for k, v in facts.items() if v is not None}) + "\n")


def program(directory: Path, text: str, library: str, libraries: list[str], tests: list[str] | None) -> None:
    about(directory, library, libraries, tests)
    repro = directory / "repro"
    repro.mkdir(exist_ok=True)
    (repro / "dune-project").write_text("(lang dune 3.0)\n")
    (repro / "dune").write_text(DUNE.format(" ".join(libraries)))
    (repro / "repro.ml").write_text(text)


def difference(original: Path, changed: Path) -> str:
    """As a patch for `patch -p1`."""
    old, new = original.name, str(changed.relative_to(original.parent))
    done = subprocess.run(
        ["git", "diff", "--no-index", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
         "--src-prefix=a/", "--dst-prefix=b/", old, new], cwd=original.parent,
        check=False, capture_output=True, text=True, errors="surrogateescape",
        env={"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"})
    # It also exits with 1 if a directory is missing.
    if done.returncode > 1 or (done.returncode and not done.stdout):
        raise ValueError(f"no patch can be made of the changes: {done.stderr}")
    header = re.compile(r"^(diff --git |--- |\+\+\+ )(.*)$", re.MULTILINE)
    return header.sub(lambda m: re.sub(rf"\b([ab])/(?:{re.escape(old)}|{re.escape(new)})/", r"\1/", m[0]), done.stdout)
