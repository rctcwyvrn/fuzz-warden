"""What went wrong, without what differs from input to input."""

import re

ATOM = re.compile(r'"((?:[^"\\]|\\.)*)"|([^\s()"]+)')
PROSE = re.compile(r"[A-Za-z][\w',.:/-]*(?: [\w',.:/-]+)+")
PLACE = re.compile(r"\S+\.mli?:\d+:\d+")


def error_of(output: str) -> str:
    _, found, text = output.partition("\n (error")
    if not found:
        # It did not get as far as the test's own report.
        lines = [" ".join(line.split()) for line in output.splitlines() if line.strip()]
        fatal = [line for line in lines if "exception" in line.lower()]
        return re.sub(r"\d+", "N", (fatal or lines or ["nothing was printed"])[-1])[:200]
    text = re.split(r'\(\s*"(?:Raised|Re-raised|Called)\b', text)[0]
    if "Assert_failure" in text and (place := PLACE.search(text)):
        return f"Assert_failure {place.group()}"
    atoms = [quoted or bare for quoted, bare in ATOM.findall(text)]
    # The first says what failed, and the next phrase which part of it. Others are data.
    chosen = atoms[:1] + [atom for atom in atoms[1:] if PROSE.fullmatch(atom)][:1]
    if len(chosen) == 1:
        chosen = atoms[:2]
    return re.sub(r"\d+", "N", ": ".join(chosen))[:200] or "an empty error"
