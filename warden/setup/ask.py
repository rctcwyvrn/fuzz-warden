"""Asks for a primary and a fallback model for each agent, and for what a new model needs."""

import os
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from warden.agent.model import ROLES
from warden.setup.providers import PROGRAMS, PROVIDERS, Provider

DOES = {
    "planner": "chooses the jobs", "developer": "changes harnesses", "explorer": "reads libraries for ideas",
    "triage": "judges crashes, and nothing checks it", "reporter": "writes up bugs",
    "reviewer": "may refuse a change; better not the developer's model"}


@dataclass
class Talk:
    """[models] and [roles] are as in the settings. Starts with those that are there."""
    ask: Callable[[str], str]
    secret: Callable[[str], str]  # does not show what is typed
    say: Callable[[str], object]
    keys: Path  # the directory for files with keys
    models: dict[str, dict] = field(default_factory=dict)
    roles: dict[str, list[str]] = field(default_factory=dict)
    offered: list[Provider | str] = field(default_factory=list)  # a string is one of [models]

    def _line(self, number: int) -> str:
        offer = self.offered[number]
        return f"{number + 1:4}  " + (f"{offer}: {self.models[offer]['model']}" if isinstance(offer, str) else offer.title)

    def _take_place(self, name: str, provider: Provider) -> None:
        """The provider's number now means this model, and another one of its models is offered last."""
        if name not in self.offered:
            self.offered[self.offered.index(provider)] = name
            self.offered.append(replace(provider, title=f"another model: {provider.title.removeprefix('another model: ')}"))
            self.say(self._line(len(self.offered) - 1))

    def _until(self, question: str, wanted: Callable[[str], object], default: str = "") -> object:
        """[wanted] raises ValueError for an answer that will not do."""
        while True:
            said = self.ask(f"{question} [{default}]: " if default else f"{question}: ").strip() or default
            try:
                return wanted(said)
            except ValueError as error:
                self.say(f"  {error}")

    def _key(self, name: str, optional: bool) -> str | None:
        path = self.keys / f"{name}.key"
        kept = path.is_file() and path.stat().st_size > 0
        note = " (not shown; Enter keeps the one that is there)" if kept else " (not shown; Enter if it needs none)" if optional else " (not shown)"
        while not (key := self.secret(f"  API key{note}: ").strip()) and not kept and not optional:
            self.say("  it needs one")
        if key:
            self.keys.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.unlink(missing_ok=True)
            with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
                out.write(key + "\n")
        return str(path) if key or kept else None

    def _new(self, provider: Provider) -> str:
        program = PROGRAMS[provider.kind]
        if shutil.which(program) is None:
            raise ValueError(f"`{program}` is not installed here")
        url = provider.base_url
        if url is None and provider.kind == "opencode":
            url = self._until("  its address, such as http://localhost:8000/v1", address)
        model = self._until("  model", some, provider.model or "")
        name = provider.name
        if name in self.models and self.models[name]["model"] != model:
            name = f"{name}-{re.sub(r'[^a-z0-9]+', '-', model.lower()).strip('-')}"
        made = {"kind": provider.kind, "program": program, "model": model}
        if url:
            made["base_url"] = url
        if provider.key and (key := self._key(name, provider.name == "other")):
            made["api_key_file"] = key
        if provider.kind == "opencode":
            self.say("  Dollars for a million tokens, by which its cost is limited. 0 if it is free.")
            paid = [self._until(f"  {what}", amount, default) for what, default in (("input", ""), ("output", ""))]
            paid.append(self._until("  cached input", amount, f"{paid[0]:g}"))
            made["usd_per_million"] = dict(zip(("input", "output", "cached_input"), paid, strict=True))
            made["usd_a_day"] = self._until("  dollars a day at most", above_zero, "10")
        self.models[name] = made
        self._take_place(name, provider)
        return name

    def _choice(self, said: str) -> str:
        if said in self.models:
            return said
        if not said.isdecimal() or not 1 <= int(said) <= len(self.offered):
            raise ValueError(f"a number from 1 to {len(self.offered)}")
        offer = self.offered[int(said) - 1]
        return offer if isinstance(offer, str) else self._new(offer)

    def _fallback(self, said: str, primary: str) -> str | None:
        if said == "-":
            return None
        if (name := self._choice(said)) == primary:
            raise ValueError("this is the primary already; - for none")
        return name

    def _proposed(self, role: str, before: list[str]) -> list[str]:
        if role in self.roles:
            return self.roles[role]
        return self.roles["developer"][::-1] if role == "reviewer" else before

    def run(self) -> None:
        self.say("Models see the harnesses, the libraries and the crashes, and so do the companies behind them.\n")
        self.offered = [*self.models, *PROVIDERS]
        for number in range(len(self.offered)):
            self.say(self._line(number))
        before: list[str] = []
        for role in ROLES:
            self.say(f"\n{role}: {DOES[role]}")
            proposed = self._proposed(role, before)
            primary = self._until("  primary", self._choice, proposed[0] if proposed else "")
            other = next((name for name in proposed if name != primary), "-")
            fallback = self._until("  fallback, - for none", lambda said, primary=primary: self._fallback(said, primary), other)
            before = [primary, fallback] if fallback else [primary]
            self.roles[role] = before
        used = {name for names in self.roles.values() for name in names}
        self.models = {name: model for name, model in self.models.items() if name in used}


def some(said: str) -> str:
    if not said:
        raise ValueError("it needs an answer")
    return said


def address(said: str) -> str:
    if not re.fullmatch(r"https?://\S+", said):
        raise ValueError("it has to start with http:// or https://")
    return said


def amount(said: str) -> float:
    try:
        number = float(said)
    except ValueError:
        number = -1
    if not 0 <= number < 1e6:
        raise ValueError("a number, 0 or more")
    return number


def above_zero(said: str) -> float:
    if (number := amount(said)) == 0:
        raise ValueError("more than 0")
    return number
