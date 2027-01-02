---
name: write
---

Changes the text and not the parsed values, since the comments in a settings file say why things are as they are.

```py-sig
def value(of) -> str
def blocks(text: str) -> list[tuple[str, list[str]]]
def ours(name: str) -> bool
def own_core(text: str, taken: list[int]) -> tuple[str, int]
def written(text: str, models: dict, roles: dict) -> str
```

```requires
text is valid TOML
```

```ensures
only [agent.models], [agent.roles] and what they replace change, and [agent] is added if there is none
a new [agent] gets a core that does not fuzz, or else the last of the daemon's
raises ValueError if any other setting would change
```

```test
twice: (the same answers) => the same text   # tests/test_setup.py::test_again_keeps_what_is_there
cores: (none is free) => the daemon's last   # tests/test_setup.py::test_takes_a_core_only_if_none_is_free
```

## Implementation

The standard library reads TOML but does not write it. Headers are found by line, which a list of lists over several lines could fool; the comparison at the end notices that.

Another daemon with settings of its own may use the core: what is free is only judged by this file.
