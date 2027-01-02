---
name: opencode
---

Builds the managed OpenCode configuration and command line for one session.

```py-sig
def document(session, settings: OpenCode, minutes: float) -> tuple[dict, str, str, str]
def arguments(program: str, settings: OpenCode, provider: str, agent: str) -> list[str]
```

```requires
session: a Session from run.py; writes and tools are what Claude would have been given
settings: config.agent.opencode, with the Tinfoil endpoint and model
```

```ensures
provider, agent and MCP server names are random per session, so project config cannot target them
policies deny every provider except ours, all plugins/skills/websearch/integrations (but our provider's, which its key is), and every tool except read/glob/grep, edit only with writes, and the session's tools
permissions deny everything, allow read/glob/grep, edit only with writes, external directories only also paths, and the session's warden tools
the answer schema is appended to the system prompt
raises if the price of the model is not in PRICES
```

```test
config: (writes=False, tools=["build"], also=[...]) => policies and permissions exclude edit/shell   # tests/test_opencode.py::test_document
```

## Implementation

The tests use stand-ins for OpenCode, which accept any configuration. After a change here or a new version, run the real one against a made-up model server: 2.5.1 was, on 2027-01-01.

OpenCode has no `--json-schema`, so the schema goes into the system prompt and `schema.py` checks the last text. The Tinfoil key is not written into the config: the provider reads `TINFOIL_API_KEY` from the environment. The price table lets OpenCode report the cost of the chosen DeepSeek model so the caps for a session and a day work. A model without a price would report zero and never reach them, so it is refused.
