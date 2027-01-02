"""`warden setup-agents`: a few questions, and then agents can work with these settings."""

import getpass
import os
import shutil
import tempfile
import tomllib
from collections.abc import Callable
from pathlib import Path

from warden.config import load
from warden.setup.ask import Talk
from warden.setup.write import written

KEYS = Path("~/.config/fuzz-warden")


def setup(path: Path, ask: Callable[[str], str] = input, secret: Callable[[str], str] = getpass.getpass,
          say: Callable[[str], object] = print, keys: Path = KEYS) -> bool:
    """Whether the file was written. Reads it without `load`, as it may be from before there were roles."""
    if not path.is_file():
        raise SystemExit(f"there is no {path}: copy example.toml first")
    path, text = path.resolve(), path.read_text()
    there = tomllib.loads(text).get("agent", {})
    talk = Talk(ask, secret, say, keys.expanduser(), dict(there.get("models", {})), dict(there.get("roles", {})))
    try:
        talk.run()
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\nnothing was changed in the settings") from None
    new = written(text, talk.models, talk.roles)
    with tempfile.TemporaryDirectory() as scratch:
        draft = Path(scratch) / "warden.toml"
        draft.write_text(new)
        load(draft)
    added = new[new.index("[agent]"):]
    if not os.access(path, os.W_OK) or not os.access(path.parent, os.W_OK):
        say(f"\n{path} cannot be written here, so nothing was. Put this where it is made, and take `cores` from the daemon's:\n\n{added}")
        return False
    beside = path.with_name(f".{path.name}.new")
    beside.write_text(new)
    shutil.copymode(path, beside)
    os.replace(beside, path)
    say(f"\nwritten to {path}:\n\n{added}\nStart them with `warden agent`. A daemon that runs needs a restart if its cores have changed.")
    return True
