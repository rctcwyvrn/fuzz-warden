---
name: providers
---

What the setup offers, so that nobody has to look up an address.

```py-sig
@dataclass(frozen=True)
class Provider: name: str; title: str; kind: str; base_url: str | None; key: bool; model: str | None
PROVIDERS: tuple[Provider, ...]
PROGRAMS: dict[str, str]  # by kind
```

```ensures
every kind has a program
```

## Implementation

Only Claude Code and OpenCode run sessions. OpenCode reaches the others by OpenAI's protocol, so a provider without it needs a gateway. Prices are asked for, since a list here would be out of date.
