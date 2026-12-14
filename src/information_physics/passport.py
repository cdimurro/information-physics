"""Portable, self-verifying Value Case passports.

A passport records what was claimed, which physical quantities back it, and what
it explicitly does *not* claim. Verification re-derives the canonical digest, so
tampering is detectable; it never certifies that the underlying source was true.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Tuple

from . import _version
from .canonical import canonical_sha256, round_floats

PASSPORT_SCHEMA = "information-physics/value-case/v1"

SCOPE_AND_NONCLAIMS: Tuple[str, ...] = (
    "This passport records arithmetic over declared inputs, not a measurement.",
    "A verified digest proves the payload is unchanged; it does not certify source truth.",
    "Fidelity tiers travel with every number; F0 means the physical state is unstated.",
    "A passport is not an authorization to spend, permit, or invest.",
    "Vector dimensions are reported per party and are never blended into one scalar.",
)


class PassportError(ValueError):
    """Raised when a passport payload is malformed or fails verification."""


def _digest_payload(document: Mapping[str, Any]) -> Dict[str, Any]:
    body = {key: value for key, value in document.items() if key != "digest"}
    return round_floats(body)


def export_value_case(
    *,
    case_id: str,
    title: str,
    accounts: Tuple[Mapping[str, Any], ...] = (),
    identification: Mapping[str, Any] | None = None,
    exergy_value_of_information: Mapping[str, Any] | None = None,
    provenance: Mapping[str, Any] | None = None,
    scope_and_nonclaims: Tuple[str, ...] = SCOPE_AND_NONCLAIMS,
) -> Dict[str, Any]:
    """Build a canonical, digest-bearing Value Case passport."""
    if not case_id:
        raise PassportError("case_id is required")
    document: Dict[str, Any] = {
        "schema": PASSPORT_SCHEMA,
        "generator": "information-physics",
        "generator_version": _version.__version__,
        "case_id": case_id,
        "title": title,
        "accounts": [
            account.to_dict() if hasattr(account, "to_dict") else dict(account)
            for account in accounts
        ],
        "identification": dict(identification) if identification else None,
        "exergy_value_of_information": (
            dict(exergy_value_of_information) if exergy_value_of_information else None
        ),
        "provenance": dict(provenance or {}),
        "scope_and_nonclaims": list(scope_and_nonclaims),
    }
    document["digest"] = canonical_sha256(_digest_payload(document))
    return document


def verify_value_case(document: Mapping[str, Any]) -> Dict[str, Any]:
    """Re-derive the digest and report what the passport does and does not prove."""
    if not isinstance(document, Mapping):
        raise PassportError("passport must be a mapping")
    if document.get("schema") != PASSPORT_SCHEMA:
        raise PassportError(f"unsupported passport schema {document.get('schema')!r}")
    claimed = document.get("digest")
    if not isinstance(claimed, str) or not claimed:
        raise PassportError("passport is missing its digest")
    try:
        recomputed = canonical_sha256(_digest_payload(document))
    except ValueError as exc:  # non-canonical payload
        raise PassportError(str(exc)) from exc
    intact = recomputed == claimed
    return {
        "valid": intact,
        "case_id": document.get("case_id"),
        "schema": document.get("schema"),
        "claimed_digest": claimed,
        "recomputed_digest": recomputed,
        "certifies_source_truth": False,
        "authorizes_spending": False,
        "scope_and_nonclaims": list(document.get("scope_and_nonclaims", [])),
    }
