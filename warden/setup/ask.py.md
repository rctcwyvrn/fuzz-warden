---
name: ask
---

The questions of `setup-agents`: for each agent a primary model and a fallback, and once for each new model what it needs.

```py-sig
@dataclass
class Talk: ask; secret; say; keys: Path; models: dict; roles: dict; offered: list
    def run(self) -> None
def some(said) -> str; def address(said) -> str; def amount(said) -> float; def above_zero(said) -> float
```

```requires
ask raises EOFError or KeyboardInterrupt if the person stops
```

```ensures
afterwards models and roles are as the settings want them, without models that nobody uses
a wrong answer is asked for again
a key is neither shown nor in the settings, and its file is readable by the user only
a number keeps its meaning: one that stood for a provider stands for the model chosen from it
```

```test
each: (answers) => roles   # tests/test_setup.py::test_primary_and_fallback_for_each
wrong: (no such number) => asked again   # tests/test_setup.py::test_wrong_answers_are_asked_again
```

## Implementation

Enter takes what is in the settings, or else what the agent before got. For the reviewer that is the developer's two the other way round.

A key is written as soon as it is typed. If the person stops later, the file stays and is offered next time.
