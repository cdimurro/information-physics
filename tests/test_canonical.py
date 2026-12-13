"""Canonical serialization and content addressing."""

import pytest

from information_physics.canonical import (
    CanonicalizationError,
    canonical_bytes,
    canonical_json,
    canonical_sha256,
    round_floats,
    sha256_hexdigest,
)


def test_key_order_does_not_change_the_digest():
    first = {"b": 1, "a": [1, 2, {"z": None, "y": True}]}
    second = {"a": [1, 2, {"y": True, "z": None}], "b": 1}
    assert canonical_json(first) == canonical_json(second)
    assert canonical_sha256(first) == canonical_sha256(second)


def test_compact_separators_and_no_whitespace():
    assert canonical_json({"a": 1, "b": [1, 2]}) == '{"a":1,"b":[1,2]}'


def test_non_finite_floats_are_rejected():
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(CanonicalizationError):
            canonical_json({"x": bad})


def test_non_string_keys_are_rejected():
    with pytest.raises(CanonicalizationError):
        canonical_json({1: "x"})


def test_unsupported_types_are_rejected():
    with pytest.raises(CanonicalizationError):
        canonical_json({"x": {1, 2}})


def test_bytes_are_utf8_of_the_canonical_json():
    payload = {"name": "exergy", "value": 1.5}
    assert canonical_bytes(payload) == canonical_json(payload).encode("utf-8")


def test_sha256_of_raw_bytes_matches_hashlib():
    import hashlib

    assert sha256_hexdigest(b"abc") == hashlib.sha256(b"abc").hexdigest()


def test_round_floats_removes_last_bit_drift():
    a = round_floats({"x": 0.1 + 0.2})
    b = round_floats({"x": 0.3})
    assert a == b
    assert canonical_sha256(a) == canonical_sha256(b)


def test_round_floats_normalizes_negative_zero():
    assert round_floats(-0.0) == 0.0
