---
name: opencode_run
---

Runs a session on OpenCode, with a model of any provider that speaks OpenAI's protocol.

```py-sig
def run(settings: Model, session: Session, log: Path, minutes: float, usd: float) -> Outcome
```

```requires
settings.kind is opencode
the session's directories are as Claude would have received them
```

```ensures
the OpenCode process group and the MCP relay process group are gone before run returns
OpenCode runs in bubblewrap with its own HOME/XDG and managed config; the MCP server runs outside through relay.py
the MCP server gets the clock (`clock.py`), from the relay's environment
its own errors (missing key, missing program, relay) become a failed Outcome, not an exception
```

```test
answer: (fake opencode stream) => answered with cost   # tests/test_opencode.py::test_run
cap: (fake cost over usd) => failed and killed   # tests/test_opencode.py::test_cost_cap
```

## Implementation

The key is read by warden and passed only in OpenCode's environment. Without a key file the key is `none`: a server on this machine may want none, but OpenCode wants one for each provider. The request, cost cap and answer parsing are `watch.py`; the configuration is `opencode.py` and the sandbox is `sandbox.py`.
