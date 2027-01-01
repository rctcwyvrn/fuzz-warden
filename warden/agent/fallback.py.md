---
name: fallback
---

Runs the same session on Tinfoil through OpenCode when Claude is limited, or when the reverse engineer failed.

```py-sig
def should_fallback(role: str, outcome: Outcome) -> bool
def run(config: Config, session: Session, log: Path, minutes: float) -> Outcome
```

```requires
config.agent.fallback is set, with a program, base URL, model and readable API key file
the session's directories are as Claude would have received them
```

```ensures
only a `limited` outcome, or a `failed` explorer, asks for fallback, and a reviewer never does
the OpenCode process group and the MCP relay process group are gone before run returns
OpenCode runs in bubblewrap with its own HOME/XDG and managed config; the MCP server runs outside through relay.py
its own errors (missing key, missing program, relay) become a failed Outcome, not an exception
```

```test
trigger: (limited roles, limited reviewer, failed explorer, failed developer) => all but the reviewer and the developer  # tests/test_fallback.py::test_should_fallback
answer: (fake opencode stream) => answered with cost   # tests/test_fallback.py::test_fallback_run
cap: (fake cost over session_usd) => failed and killed  # tests/test_fallback.py::test_fallback_cost_cap
```

## Implementation

The reviewer has to be another model than the one that wrote the change. While Claude is limited, the change waits for it in `loop/turn.py`.

The Tinfoil key is read by warden and passed only in OpenCode's environment; the generated managed config has a random provider, agent and MCP server name per session. The request, cost cap and answer parsing are `watch.py`; the configuration is `opencode.py` and the sandbox is `sandbox.py`. A failed fallback after a Claude limit keeps the `limited` outcome in run.py, so the pause still happens.
