"""Deterministic canonical JSON and SHA-256 content addressing.

Every artifact in this package is content addressed: the same value must hash to
the same digest on every platform, Python version and dict insertion order, so
serialization is restricted to sorted keys, compact separators and finite floats.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any


class CanonicalizationError(ValueError):
    """Raised when a value cannot be represented canonically."""


def _validate(value: Any, path: str) -> None:
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CanonicalizationError(f"non-finite float at {path}: {value!r}")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalizationError(f"non-string key at {path}: {key!r}")
            _validate(item, f"{path}.{key}")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate(item, f"{path}[{index}]")
        return
    if value is None or isinstance(value, (str, int, bool)):
        return
    raise CanonicalizationError(f"unsupported type at {path}: {type(value).__name__}")


def canonical_json(value: Any) -> str:
    """Serialize ``value`` to deterministic compact JSON."""
    _validate(value, "$")
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def canonical_bytes(value: Any) -> bytes:
    """UTF-8 encoding of :func:`canonical_json`."""
    return canonical_json(value).encode("utf-8")


def canonical_sha256(value: Any) -> str:
    """Hex SHA-256 digest of the canonical encoding of ``value``."""
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def sha256_hexdigest(payload: bytes) -> str:
    """Hex SHA-256 digest of raw bytes."""
    return hashlib.sha256(payload).hexdigest()


def portable_numbers(value: Any) -> Any:
    """Recursively write whole floats as ints, so a JSON client cannot change a digest.

    JavaScript re-serializes ``1.0`` as ``1``, which Python would then hash differently.
    """
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {key: portable_numbers(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [portable_numbers(item) for item in value]
    return value


def round_floats(value: Any, digits: int = 12) -> Any:
    """Recursively round floats so digests survive last-bit arithmetic drift."""
    if isinstance(value, float):
        rounded = round(value, digits)
        return 0.0 if rounded == 0 else rounded
    if isinstance(value, dict):
        return {key: round_floats(item, digits) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [round_floats(item, digits) for item in value]
    return value
