---
name: setup
---

`warden setup-agents`: after it, `warden agent` works with these settings.

```py-sig
KEYS: Path
def setup(path: Path, ask=input, secret=getpass.getpass, say=print, keys: Path = KEYS) -> bool
```

```ensures
the file is replaced at once, after `load` has accepted the new text, or not at all
a file that cannot be written is left alone, and the text is shown
no model is called
```

```test
stop: (the person stops) => the file is as before   # tests/test_setup.py::test_nothing_is_lost_when_it_stops
read_only: (settings in nix's store) => shown   # tests/test_setup.py::test_read_only_settings_are_shown
old: (from before there were roles) => works   # tests/test_setup.py::test_settings_from_before
```

## Implementation

Does not try the models: `warden agent --once` does, and `warden jobs N` says what each answered.
