---
name: model
---

Any model can work for any agent. A model is a program that runs sessions, a provider behind it, and its limits; a role names one model as primary and perhaps one as fallback.

```py-sig
ROLES, WORKERS: tuple[str, ...]; ASIDE: str; KINDS: the programs there are
@dataclass(frozen=True)
class Price: input: float; output: float; cached_input: float
@dataclass(frozen=True)
class Model: kind: str; program: str; model: str; base_url; api_key_file; usd_per_million; usd_a_day
def models(raw: dict[str, dict]) -> dict[str, Model]
def roles(raw: dict[str, list[str]], known: dict[str, Model]) -> dict[str, tuple[str, ...]]
```

```ensures
every role has one or two different models, and all of them are there
a model of OpenCode has an address, a price and a limit for a day
Claude Code is not sent to another address with the login
raises ValueError, with the name of the table, for anything else; TypeError for unknown keys
```

```test
models: (no price, no key for another address) => ValueError   # tests/test_models.py::test_models_are_checked
roles: (none, twice the same, three, unknown) => ValueError   # tests/test_models.py::test_roles_are_checked
```

## Implementation

A price is required because OpenCode reports what a session cost by it: without one the cost is zero, and no limit holds. Claude Code knows its own prices.

A new program needs a name in KINDS, a file like `claude_run.py`, and an entry in RUNNERS of `run.py` and PROGRAMS of `setup/providers.py`.
