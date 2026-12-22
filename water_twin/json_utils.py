"""Strict JSON loading helpers shared by configuration and telemetry readers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value!r} is not permitted")


def load_json_file(path: str | Path, *, error_type: type[Exception], description: str) -> Any:
    """Load RFC-compliant JSON and fail closed on duplicate keys/constants."""
    source = Path(path)
    try:
        with source.open("r", encoding="utf-8") as handle:
            return json.load(
                handle,
                object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            )
    except OSError as exc:
        raise error_type(f"Cannot read {description} {source}: {exc}") from exc
    except (ValueError, UnicodeError) as exc:
        raise error_type(f"Invalid strict JSON in {description} {source}: {exc}") from exc
