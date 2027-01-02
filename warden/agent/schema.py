"""The JSON answer of an OpenCode session, checked against the session's schema."""

import json
from collections.abc import Iterator


def _problems(schema: dict, value: object, path: str = "$") -> Iterator[str]:
    if "enum" in schema and value not in schema["enum"]:
        yield f"{path} is not one of {schema['enum']!r}"
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            yield f"{path} is not an object"
            return
        for key in schema.get("required", []):
            if key not in value:
                yield f"{path}.{key} is missing"
        properties = schema.get("properties", {})
        for key, sub in properties.items():
            if key in value:
                yield from _problems(sub, value[key], f"{path}.{key}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    yield f"{path}.{key} is not allowed"
    elif kind == "array":
        if not isinstance(value, list):
            yield f"{path} is not an array"
            return
        for index, item in enumerate(value):
            yield from _problems(schema.get("items", {}), item, f"{path}[{index}]")
    elif kind == "string":
        if not isinstance(value, str):
            yield f"{path} is not a string"
    elif kind == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            yield f"{path} is not an integer"
    elif kind == "boolean":
        if not isinstance(value, bool):
            yield f"{path} is not a boolean"
    elif kind is not None:
        raise ValueError(f"the schema has a type this check does not know: {kind}")


def answer(schema: dict, text: str) -> dict:
    """The JSON object in [text] that fits [schema], or ValueError."""
    values: list[object] = []
    decoder = json.JSONDecoder()
    try:
        values.append(json.loads(text.strip()))
    except ValueError:
        pass
    for start, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[start:])
        except ValueError:
            continue
        values.append(value)
    wrong = None
    for value in values:
        if not isinstance(value, dict):
            continue
        problems = list(_problems(schema, value))
        if not problems:
            return value
        wrong = wrong or problems[0]
    raise ValueError(wrong or "there is no JSON object in the answer")
