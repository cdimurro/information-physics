"""Tools 5 & 6 (seal_passport, verify_passport): Self-reproducing v2 SHA-256 passports.

A v2 passport stores (kind, input, result, parent_passport_digest) and seals them with
canonical SHA-256. Sealing verifies result == compute(kind, input) so forged results
are rejected. Verification checks digest integrity, re-executes input to verify
reproduction, and validates any supplied parent passport chain. Legacy v1 passports
remain readable for digest verification.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Mapping, Optional, Tuple

from . import _version
from ._schemas_tools import SEAL_PASSPORT_SCHEMA, VERIFY_PASSPORT_SCHEMA
from ._strict import check_fields
from .canonical import canonical_json, canonical_sha256, portable_numbers, round_floats
from .capture_gap import audit_capture_gap
from .decision import evaluate_case
from .evidence import audit_evidence
from .portfolio import allocate_portfolio

PASSPORT_SCHEMA_V2 = "information-physics/passport/v2"
PASSPORT_SCHEMA_V1 = "information-physics/value-case/v1"
SUPPORTED_KINDS: Tuple[str, ...] = (
    "audit_evidence",
    "evaluate_case",
    "allocate_portfolio",
    "audit_capture_gap",
)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")

SCOPE_AND_NONCLAIMS: Tuple[str, ...] = (
    "This passport records deterministic arithmetic over declared inputs, not a measurement.",
    "An unsigned SHA-256 digest detects edits only against an anchored or retained digest.",
    "Self-reproduction proves result == compute(input), not that input claims were true.",
    "A passport does not grant safety clearance, legal entitlement, or spending authority.",
    "Two-Ledger parties, native units, and fidelity tiers are never blended into one scalar.",
)


class PassportError(ValueError):
    """Raised when a passport payload is malformed, forged, or unsupported."""


def _with_standard_nonclaims(extra: Any) -> list:
    """Callers may add non-claims but never remove or replace the standard ones."""
    if extra is None:
        extra = []
    if not isinstance(extra, (list, tuple)):
        raise PassportError("scope_and_nonclaims must be a list of strings")
    added = [str(item) for item in extra if item not in SCOPE_AND_NONCLAIMS]
    return list(SCOPE_AND_NONCLAIMS) + added


def compute_kind(kind: str, input_payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Deterministically execute a supported v1.1 engine kind on input_payload."""
    if kind == "audit_evidence":
        return audit_evidence(input_payload)
    if kind == "evaluate_case":
        return evaluate_case(input_payload)
    if kind == "allocate_portfolio":
        return allocate_portfolio(input_payload)
    if kind == "audit_capture_gap":
        return audit_capture_gap(input_payload)
    raise PassportError(f"unsupported passport kind {kind!r}; expected one of {SUPPORTED_KINDS}")


def _document_digest(doc: Mapping[str, Any]) -> str:
    body = {k: v for k, v in doc.items() if k != "digest"}
    if doc.get("schema") == PASSPORT_SCHEMA_V1:
        return canonical_sha256(round_floats(body))
    return canonical_sha256(portable_numbers(body))


def _comparable_result(result: Mapping[str, Any]) -> Dict[str, Any]:
    return portable_numbers(round_floats(dict(result)))


def _validate_parent_digest(raw: Any) -> Optional[str]:
    if raw is None:
        return None
    if isinstance(raw, Mapping):
        raw = raw.get("digest")
    digest = str(raw).strip().lower()
    if not _HEX64.match(digest):
        raise PassportError(f"parent_passport_digest must be a 64-char hex SHA-256, got {raw!r}")
    return digest


def seal_passport(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Compute or verify result == compute(kind, input) and seal a canonical v2 passport."""
    check_fields(payload, SEAL_PASSPORT_SCHEMA["properties"], "seal_passport")
    kind = str(payload.get("kind", "")).strip()
    if kind not in SUPPORTED_KINDS:
        raise PassportError(f"kind must be one of {SUPPORTED_KINDS}, got {kind!r}")
    inp = payload.get("input")
    if not isinstance(inp, Mapping):
        raise PassportError("seal_passport requires an 'input' object")

    # Compute from exactly what gets stored, or verification cannot reproduce the result.
    stored_input = portable_numbers(dict(inp))
    canonical_json(stored_input)
    final_result = _comparable_result(compute_kind(kind, stored_input))
    supplied = payload.get("result")
    if supplied is not None:
        if not isinstance(supplied, Mapping):
            raise PassportError("supplied 'result' must be an object")
        if canonical_sha256(_comparable_result(supplied)) != canonical_sha256(final_result):
            raise PassportError(
                "supplied result does not match deterministic recomputation of input"
            )

    parent_digest = _validate_parent_digest(
        payload.get("parent_passport_digest", payload.get("parent_passport"))
    )
    title = str(
        payload.get("title")
        or final_result.get("title")
        or final_result.get("case_id")
        or f"{kind}-passport"
    )
    provenance = payload.get("provenance") or {}
    if not isinstance(provenance, Mapping):
        raise PassportError("provenance must be an object")
    scope = _with_standard_nonclaims(payload.get("scope_and_nonclaims"))

    doc: Dict[str, Any] = {
        "schema": PASSPORT_SCHEMA_V2,
        "generator": "information-physics",
        "generator_version": _version.__version__,
        "kind": kind,
        "title": title,
        "parent_passport_digest": parent_digest,
        "input": stored_input,
        "result": final_result,
        "provenance": portable_numbers(round_floats(dict(provenance))),
        "scope_and_nonclaims": scope,
    }
    doc["digest"] = _document_digest(doc)
    return doc


def verify_passport(
    payload: Mapping[str, Any],
    *,
    parent_passport: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Verify digest integrity, input->result self-reproduction, and optional parent chain."""
    if not isinstance(payload, Mapping):
        raise PassportError("verify_passport payload must be an object")
    if "passport" in payload and isinstance(payload["passport"], Mapping):
        check_fields(payload, VERIFY_PASSPORT_SCHEMA["properties"], "verify_passport")
        doc: Mapping[str, Any] = payload["passport"]
        parent = payload.get("parent_passport") if parent_passport is None else parent_passport
    else:
        doc = payload
        parent = parent_passport

    schema = doc.get("schema")
    claimed = doc.get("digest")
    if not isinstance(claimed, str) or not claimed:
        raise PassportError("passport is missing its digest")

    try:
        recomputed = _document_digest(doc)
    except ValueError as exc:
        raise PassportError(str(exc)) from exc
    digest_valid = recomputed == claimed

    if schema == PASSPORT_SCHEMA_V1:
        return {
            "valid": digest_valid,
            "schema": schema,
            "legacy_v1": True,
            "case_id": doc.get("case_id"),
            "digest_valid": digest_valid,
            "reproduced": None,
            "parent_chain_valid": None,
            "claimed_digest": claimed,
            "recomputed_digest": recomputed,
            "certifies_source_truth": False,
            "authorizes_spending": False,
            "scope_and_nonclaims": _with_standard_nonclaims(doc.get("scope_and_nonclaims")),
        }

    if schema != PASSPORT_SCHEMA_V2:
        raise PassportError(f"unsupported passport schema {schema!r}")

    kind = str(doc.get("kind", ""))
    inp = doc.get("input")
    claimed_result = doc.get("result")
    reproduced = False
    reproduction_error: Optional[str] = None
    if kind in SUPPORTED_KINDS and isinstance(inp, Mapping) and isinstance(claimed_result, Mapping):
        try:
            fresh = _comparable_result(compute_kind(kind, inp))
            reproduced = canonical_sha256(fresh) == canonical_sha256(
                _comparable_result(claimed_result)
            )
        except Exception as exc:
            reproduced = False
            reproduction_error = str(exc)
    else:
        reproduction_error = f"invalid kind {kind!r}, input, or result in passport"

    declared_parent = doc.get("parent_passport_digest")
    parent_chain_valid: Optional[bool] = None
    if parent is not None:
        if not isinstance(parent, Mapping):
            parent_chain_valid = False
        elif not declared_parent:
            parent_chain_valid = False
        else:
            parent_check = verify_passport(parent)
            parent_chain_valid = bool(
                parent_check["valid"] and parent.get("digest") == declared_parent
            )

    overall_valid = digest_valid and reproduced and (parent_chain_valid is not False)
    out: Dict[str, Any] = {
        "valid": overall_valid,
        "schema": schema,
        "legacy_v1": False,
        "kind": kind,
        "title": doc.get("title"),
        "digest_valid": digest_valid,
        "reproduced": reproduced,
        "parent_digest_present": declared_parent is not None,
        "parent_chain_valid": parent_chain_valid,
        "claimed_digest": claimed,
        "recomputed_digest": recomputed,
        "certifies_source_truth": False,
        "authorizes_spending": False,
        "scope_and_nonclaims": _with_standard_nonclaims(doc.get("scope_and_nonclaims")),
    }
    if reproduction_error is not None:
        out["reproduction_error"] = reproduction_error
    return out
