"""JSON Schema input definitions for the 6 curated v1.1 Information Physics MCP tools."""

from __future__ import annotations

from typing import Any, Dict

from ._schemas_primitives import (
    CASE_SCHEMA,
    CHANNEL_SCHEMA,
    CONTINUOUS_PRIOR_SCHEMA,
    FIDELITY_SCHEMA,
    QUANTITY_SCHEMA,
    WORLD_SCHEMA,
)

AUDIT_EVIDENCE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "currency": {"type": "string"},
        "worlds": {"type": "array", "items": WORLD_SCHEMA, "minItems": 1},
        "continuous_prior": CONTINUOUS_PRIOR_SCHEMA,
        "current_channel": CHANNEL_SCHEMA,
        "candidate_channels": {"type": "array", "items": CHANNEL_SCHEMA},
        "compare_distributions": {
            "type": "object",
            "required": ["p", "q"],
            "properties": {
                "p": {"type": "object", "additionalProperties": {"type": "number", "minimum": 0}},
                "q": {"type": "object", "additionalProperties": {"type": "number", "minimum": 0}},
            },
            "additionalProperties": False,
        },
        "claim": {
            "type": "object",
            "required": ["value_by_world", "threshold"],
            "properties": {
                "statement": {"type": "string"},
                "threshold": {"type": "number"},
                "relation": {"type": "string", "enum": ["at_least", "at_most"]},
                "value_by_world": {"type": "object", "additionalProperties": {"type": "number"}},
            },
            "additionalProperties": False,
        },
        "world_breach_flags": {"type": "object", "additionalProperties": {"type": "boolean"}},
        "max_breach_probability": {"type": "number", "minimum": 0, "exclusiveMaximum": 1},
        "authorized_budget_units": {"type": "integer", "minimum": 0},
    },
    "additionalProperties": False,
}

EVALUATE_CASE_SCHEMA: Dict[str, Any] = CASE_SCHEMA

ALLOCATE_PORTFOLIO_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["cases"],
    "properties": {
        "cases": {"type": "array", "items": CASE_SCHEMA, "minItems": 1},
        "budget_currency": {"type": ["number", "null"], "minimum": 0},
        "max_projects": {"type": ["integer", "null"], "minimum": 0},
        "capital_basis": {"type": "string", "enum": ["expected", "worst_case_peak"]},
        "optimizer": {"type": "string", "enum": ["exact_mckp", "greedy"]},
        "work_budget_units": {"type": "integer", "minimum": 1},
        "discount_rate": {"type": "number", "minimum": 0},
        "periods": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "budget_currency": {"type": ["number", "null"], "minimum": 0},
                    "max_projects": {"type": ["integer", "null"], "minimum": 0},
                    "discount_factor": {"type": "number", "exclusiveMinimum": 0},
                    "rollover_unused": {"type": "boolean"},
                    "eligible_case_ids": {"type": "array", "items": {"type": "string"}},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}

_GAP_SIDE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["amount"],
    "properties": {
        "amount": QUANTITY_SCHEMA,
        "unit": {"type": "string"},
        "currency": {"type": "string"},
        "period": {"type": "string"},
        "basis": {"type": ["string", "null"]},
        "fidelity": {**FIDELITY_SCHEMA, "description": "Unstated is F0, which blocks."},
        "exclusivity": {"type": "string"},
        "exclusivity_verified": {
            "type": "boolean",
            "description": "Must be true for the gap to be computed.",
        },
    },
    "additionalProperties": False,
}

AUDIT_CAPTURE_GAP_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "title": {"type": "string"},
        "capture": _GAP_SIDE_SCHEMA,
        "attributed_value": _GAP_SIDE_SCHEMA,
        "consequence": {
            "type": "object",
            "required": ["amount", "unit"],
            "properties": {
                "amount": QUANTITY_SCHEMA,
                "unit": {"type": "string"},
                "metric": {"type": "string"},
                "period": {"type": "string"},
                "fidelity": FIDELITY_SCHEMA,
                "currency": {"type": "string"},
            },
            "additionalProperties": False,
        },
        "claims": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["amount"],
                "properties": {
                    "id": {"type": "string"},
                    "party": {"type": "string"},
                    "amount": QUANTITY_SCHEMA,
                    "unit": {"type": "string"},
                    "period": {"type": "string"},
                    "fidelity": FIDELITY_SCHEMA,
                    "currency": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}

SEAL_PASSPORT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["kind", "input"],
    "properties": {
        "kind": {
            "type": "string",
            "enum": ["audit_evidence", "evaluate_case", "allocate_portfolio", "audit_capture_gap"],
        },
        "input": {"type": "object"},
        "result": {"type": "object"},
        "parent_passport_digest": {"type": ["string", "null"]},
        "parent_passport": {"type": ["object", "null"]},
        "title": {"type": "string"},
        "provenance": {"type": "object"},
        "scope_and_nonclaims": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}

VERIFY_PASSPORT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["passport"],
    "properties": {
        "passport": {"type": "object"},
        "parent_passport": {"type": ["object", "null"]},
    },
    "additionalProperties": False,
}

TOOL_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "audit_evidence": AUDIT_EVIDENCE_SCHEMA,
    "evaluate_case": EVALUATE_CASE_SCHEMA,
    "allocate_portfolio": ALLOCATE_PORTFOLIO_SCHEMA,
    "audit_capture_gap": AUDIT_CAPTURE_GAP_SCHEMA,
    "seal_passport": SEAL_PASSPORT_SCHEMA,
    "verify_passport": VERIFY_PASSPORT_SCHEMA,
}
