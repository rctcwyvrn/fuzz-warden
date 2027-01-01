---
name: load
---

Reads the settings into frozen values, so that nothing changes them while the daemon runs.

```py-sig
def load(path: Path) -> Config
```

```requires
path: a TOML file with every key of Config; only [agent] may be left out, and then as a whole
```

```ensures
state and source have ~ expanded
raises if a key is missing or unknown, or a core is listed twice, also once for the daemon and once for the agent; every setting of a package may be left out
```

```test
values_args: (warden.toml) => variants["values"].args == ("-r0",)   # tests/test_pure.py::test_config_and_commit
```

## Implementation

Unknown keys fail because they are passed to the constructor. A typo must not turn into a default.
