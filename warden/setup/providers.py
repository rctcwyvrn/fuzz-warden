"""What `setup-agents` offers. Anything else that speaks OpenAI's protocol works too, by its address."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    name: str  # also of the model in the settings, and of the file with the key
    title: str
    kind: str  # one of model.KINDS
    base_url: str | None = None
    key: bool = True
    model: str | None = None  # proposed


PROVIDERS = (
    Provider("claude", "Claude Code, with its login", "claude-code", key=False, model="opus"),
    Provider("anthropic", "Claude Code, with a key for Anthropic's API", "claude-code", model="opus"),
    Provider("openai", "OpenAI, through OpenCode", "opencode", "https://api.openai.com/v1"),
    Provider("gemini", "Google Gemini, through OpenCode", "opencode", "https://generativelanguage.googleapis.com/v1beta/openai"),
    Provider("openrouter", "OpenRouter, through OpenCode", "opencode", "https://openrouter.ai/api/v1"),
    Provider("tinfoil", "Tinfoil, through OpenCode", "opencode", "https://inference.tinfoil.sh/v1"),
    Provider("ollama", "Ollama on this machine, through OpenCode", "opencode", "http://localhost:11434/v1", key=False),
    Provider("other", "another server with OpenAI's protocol, through OpenCode", "opencode"),
)
PROGRAMS = {"claude-code": "claude", "opencode": "opencode"}
