"""JSON Schema input definitions for the 10 curated Information Physics MCP tools."""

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

# A reference rather than a fourth copy of the Case schema, which keeps tools/list small.
_CASE_REFERENCE: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "actions"],
    "description": "The same object evaluate_case takes, with candidate_channels.",
}

PRICE_MEASUREMENT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["case"],
    "properties": {
        "case": _CASE_REFERENCE,
        "channel_id": {
            "type": "string",
            "description": "Candidate channel to price. Optional when the case has only one.",
        },
    },
    "additionalProperties": False,
}

RANK_MEASUREMENTS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["case"],
    "properties": {"case": _CASE_REFERENCE},
    "additionalProperties": False,
}

RENDER_DECISION_BRIEF_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["payload"],
    "properties": {
        "payload": {
            "type": "object",
            "description": "Output of evaluate_case, allocate_portfolio or audit_capture_gap, "
            "or a passport that seals one.",
        },
        "format": {"type": "string", "enum": ["markdown", "html"]},
    },
    "additionalProperties": False,
}

VALUE_EXERGY_MATCH_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "description": "Supply exactly one of match or ledger_record.",
    "properties": {
        "match": {
            "type": "object",
            "description": "An exergy match: exergy_destruction_avoided_mwh (or the "
            "Exergy Ledger match_symbiosis field exergy_destroyed_avoided_mwh, or "
            "exergy_destroyed_before_mwh and exergy_destroyed_after_mwh), with optional "
            "sink_c, fidelity_tier, financial_savings_currency, currency, "
            "protected_threshold_met, source_fx, demand_fx, period, baseline, party.",
        },
        "ledger_record": {
            "type": "object",
            "description": "An exergy ledger record with thermal_energy_mwh, energy_mwh or "
            "exergy_destroyed_mwh, and optional source_c, source_c_min, source_c_max, "
            "temperature_basis, fidelity_tier, record_id. Also needs exergy_price_per_mwh, "
            "retrofit_capital and sensor_cost.",
        },
        "exergy_price_per_mwh": {"type": "number", "minimum": 0},
        "retrofit_capital": {"type": "number", "minimum": 0},
        "sensor_cost": {"type": "number", "minimum": 0},
        "sink_c": {"type": "number"},
        "currency": {"type": "string"},
    },
    "additionalProperties": False,
}

TOOL_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "audit_evidence": AUDIT_EVIDENCE_SCHEMA,
    "evaluate_case": EVALUATE_CASE_SCHEMA,
    "price_measurement": PRICE_MEASUREMENT_SCHEMA,
    "rank_measurements": RANK_MEASUREMENTS_SCHEMA,
    "allocate_portfolio": ALLOCATE_PORTFOLIO_SCHEMA,
    "audit_capture_gap": AUDIT_CAPTURE_GAP_SCHEMA,
    "value_exergy_match": VALUE_EXERGY_MATCH_SCHEMA,
    "render_decision_brief": RENDER_DECISION_BRIEF_SCHEMA,
    "seal_passport": SEAL_PASSPORT_SCHEMA,
    "verify_passport": VERIFY_PASSPORT_SCHEMA,
}
