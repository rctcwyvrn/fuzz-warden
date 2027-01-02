---
name: watch
---

Watches one OpenCode process and turns its JSON stream into an Outcome.

```py-sig
class Events: text: str; cost: float; last: str; error: str | None
    def line(self, raw: bytes) -> None
def stop(process: subprocess.Popen | None) -> None
    def limited(self) -> bool
def watch(session, command: list[str], env: dict[str, str], log: Path, minutes: float, limit: float) -> Outcome
```

```requires
command: the bubblewrap command that runs opencode run --format json
session: a Session whose task, schema and directory are already set up
```

```ensures
the task goes to the process's stdin; stdout and stderr are written to log and read as JSON lines
text is the last step's text parts, cost is the sum of every step_finish cost
the process group is killed and waited for before returning, for timeout, cost cap, success and error alike
outcome is answered only if that text has a JSON object fitting session.schema
cost over limit, if that is not 0, or time over minutes is failed, as is a missing/invalid answer
limited instead if the provider's error speaks of a limit
```

```test
stream: (fake opencode with start/text/finish lines) => cost and answer   # tests/test_opencode.py::test_run
provider: (an error 429) => limited   # tests/test_opencode.py::test_provider_limit
cap: (step_finish cost over limit) => failed, exceeds   # tests/test_opencode.py::test_cost_cap
```

## Implementation

Output is read with selectors, not a thread, so warden stays single-threaded for its later fork/exec. The task is written non-blocking alongside reading so a large task cannot fill the pipe. A non-zero exit is only reported when there is no text, because OpenCode can print harmless diagnostics to stderr; any real failure usually has no valid final answer.
