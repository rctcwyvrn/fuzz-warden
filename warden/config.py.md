---
name: load
---

Reads the settings into frozen values, so that nothing changes them while the daemon runs.

```py-sig
ABILITIES: which options of afl-fuzz need the fuzzer to be built for them
def load(path: Path) -> Config
```

```requires
path: a TOML file with every key of Config; only [agent] may be left out, and then as a whole, and borrow, push_to and summary of [agent]
```

```ensures
state and source have ~ expanded
raises if a key is missing or unknown, or a core is listed twice, also once for the daemon and once for the agent, or the agent would borrow a core that is not the daemon's; every setting of a package may be left out
a target to skip is not checked here, as the settings do not know the targets: `status` names those that do not exist
[agent] needs models and roles, which `agent/model.py` checks; settings from before there were any raise, and name `setup-agents`
[agent.summary] names one of [agent.models]
```

```test
values_args: (example.toml) => variants["values"].args == ("-r0",)   # tests/test_pure.py::test_config_and_commit
before: (a TOML file with a model in [agent]) => ValueError   # tests/test_models.py::test_settings_from_before
```

## Implementation

Unknown keys fail because they are passed to the constructor. A typo must not turn into a default.
