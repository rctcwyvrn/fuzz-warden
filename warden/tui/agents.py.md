---
name: agents
---

What each agent and each model does, and what its limits still allow, by the same rules as the loop itself.

```py-sig
def agents(conn: sqlite3.Connection, config: Config, now: float) -> Agents | None
def loop(config: Config) -> str | None
```

```ensures
None without an [agent] in the settings
a role runs, or is busy, only while the loop holds its lock; a session that is open without the loop is LOST
a role rests only if all of its models do, is full once the day's sessions are used, and is paused only if it plans
models come in the order of the settings, also those that no role uses
```

```test
states: (a store that is made up) => what each does       # tests/test_tui_agents.py::test_states
dead: (open sessions, and no loop) => LOST                 # tests/test_tui_agents.py::test_a_loop_that_died
```

## Implementation

`busy` is an attempt without a session: the gate measures, a report is checked, or a change waits for its review. That can take hours, and would look idle otherwise.

`warden gate` and `planted` hold the same lock, so `loop` reads the command line of its holder, and takes the first word that is one of the commands: a branch may be called agent too.

Limits are those of the settings that the tui was started with. A loop that started earlier may have others. What a session costs is known only when a model ends, so one that runs now is missing from `usd`.
