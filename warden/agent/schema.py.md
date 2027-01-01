---
name: schema
---

Checks the answer that a fallback session printed as JSON against the same schema that Claude Code gets.

```py-sig
def answer(schema: dict, text: str) -> dict
```

```requires
schema: a JSON schema of the subset the sessions use: object, array, string, integer, boolean, enum, required, properties, items
text: what the fallback session said when it stopped
```

```ensures
returns a dict only if it satisfies schema
raises ValueError if no JSON object in text satisfies it, saying the first problem or that there is none
```

```test
parse: (valid object with surrounding text) => object   # tests/test_fallback.py::test_answer
reject: (missing field, wrong type, bad enum) => ValueError   # tests/test_fallback.py::test_answer
```

## Implementation

Claude Code enforces `--json-schema` itself; OpenCode has no such flag. The fallback asks for the schema in its system prompt, then this scans for JSON objects so that prose or a code fence around the answer does not lose it. It is only used for answers of the fallback, never to judge a report or a harness.
