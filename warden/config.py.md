---
name: load
---

Reads the settings into frozen values, so that nothing changes them while the daemon runs.

```py-sig
@dataclass(frozen=True)
class Fallback: program: str; base_url: str; model: str; api_key_file: Path
def load(path: Path) -> Config
```

```requires
path: a TOML file with every key of Config; only [agent] and its optional [agent.fallback] may be left out, and then as a whole
```

```ensures
state and source have ~ expanded
raises if a key is missing or unknown, or a core is listed twice, also once for the daemon and once for the agent; every setting of a package may be left out
a target to skip is not checked here, as the settings do not know the targets: `status` names those that do not exist
[agent.fallback] needs all four of its keys, and expands ~ in api_key_file
```

```test
values_args: (warden.toml) => variants["values"].args == ("-r0",)   # tests/test_pure.py::test_config_and_commit
fallback: (a TOML file with [agent.fallback]) => Fallback values  # tests/test_fallback.py::test_fallback_config
```

## Implementation

Unknown keys fail because they are passed to the constructor. A typo must not turn into a default. The fallback table is optional so a configuration without a Tinfoil key keeps working, and clover can add it for the `fuzz-warden` user only.
