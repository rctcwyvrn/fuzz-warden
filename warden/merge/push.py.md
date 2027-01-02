---
name: push
---

What the agents have made is otherwise on one machine only. With `push_to` in `[agent]`, their branch is copied to a repository elsewhere whenever it has changed: a merge, a revert, or new commits from main.

```py-sig
SECONDS = 300
def last(conn: sqlite3.Connection) -> dict | None
def push(conn: sqlite3.Connection, config: Config) -> str | None
```

```requires
config.agent is set
git can write to push_to without asking anything: a key that ssh finds, or GIT_SSH_COMMAND
```

```ensures
without push_to, nothing leaves the machine
only config.agent.branch is pushed: not main, no tags, and nothing from the state directory
never with force: if the other side has commits of its own, it stays as it is, and the answer says so
a failure raises nothing, and the next call tries again
nothing is sent if the same commit went to the same place last
```

```test
changes: (a new commit) => pushed once   # tests/test_push.py::test_pushes_what_changed
elsewhere: (another push_to) => pushed there too   # tests/test_push.py::test_pushes_what_changed
theirs: (the other side went on) => refused, and not overwritten   # tests/test_push.py::test_never_overwrites
off: (no push_to) => None   # tests/test_push.py::test_off
loop: (one round of the agents) => pushed   # tests/test_push.py::test_every_round_pushes
```

## Implementation

The last push is known from the store's events, so a round without a change needs no network. Harnesses say which bugs are known and unreported, so **the repository has to be private**. Warden cannot check that.

GIT_SSH_COMMAND is the only one of git's variables that is kept. Agents do not get it: their sessions start with a short list of variables (`agent/run.py`).
