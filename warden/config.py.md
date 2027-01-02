---
name: load
---

Reads the settings into frozen values, so that nothing changes them while the daemon runs.

```py-sig
ABILITIES: which options of afl-fuzz need the fuzzer to be built for them
@dataclass(frozen=True)
class OpenCode: program: str; base_url: str; model: str; api_key_file: Path; first: bool; usd_a_day: float
def load(path: Path) -> Config
```

```requires
path: a TOML file with every key of Config; only [agent] and its optional [agent.opencode] may be left out, and then as a whole, and push_to of [agent]
```

```ensures
state and source have ~ expanded
raises if a key is missing or unknown, or a core is listed twice, also once for the daemon and once for the agent; every setting of a package may be left out
a target to skip is not checked here, as the settings do not know the targets: `status` names those that do not exist
[agent.opencode] needs all of its keys, expands ~ in api_key_file, and raises if usd_a_day is not more than 0
```

```test
values_args: (example.toml) => variants["values"].args == ("-r0",)   # tests/test_pure.py::test_config_and_commit
opencode: (a TOML file with [agent.opencode]) => its values  # tests/test_opencode.py::test_settings
```

## Implementation

Unknown keys fail because they are passed to the constructor. A typo must not turn into a default. `[agent.opencode]` is optional so a configuration without a Tinfoil key keeps working, and clover can add it for the `fuzz-warden` user only.
