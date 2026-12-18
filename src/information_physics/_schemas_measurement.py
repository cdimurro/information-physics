"""JSON Schemas for measurement economics and portfolio budgeting tools."""

from __future__ import annotations

from typing import Any, Dict

from .accounts import FIDELITY_TIERS
from .identification import CLAIM_RELATIONS

_MEASUREMENT_WORLD_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "exergy_destroyed_mwh"],
    "properties": {
        "id": {"type": "string", "description": "Unique physical world-state identifier."},
        "description": {"type": "string", "description": "Plain-English physical state."},
        "value": {"type": "number", "default": 0.0},
        "probability": {"type": ["number", "null"], "minimum": 0},
        "protected_requirement_met": {
            "type": "boolean",
            "default": True,
            "description": "Whether hard safety, thermal, or compliance limits hold in this world.",
        },
        "exergy_destroyed_mwh": {
            "type": "number",
            "minimum": 0,
            "description": "Avoidable exergy destruction in MWh_ex for this physical state.",
        },
    },
}

_MEASUREMENT_CHANNEL_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id"],
    "properties": {
        "id": {"type": "string", "description": "Sensor, meter, assay, or audit identifier."},
        "description": {"type": "string"},
        "cost": {
            "type": "number",
            "minimum": 0,
            "default": 0.0,
            "description": "Upfront measurement cost denominated directly in `currency`.",
        },
        "accuracy": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
            "description": "Shorthand accuracy in [0, 1] when a full `matrix` is not supplied.",
        },
        "matrix": {
            "type": "object",
            "description": "Optional explicit row-stochastic map {world_id: {signal: P}}.",
            "additionalProperties": {
                "type": "object",
                "additionalProperties": {"type": "number", "minimum": 0, "maximum": 1},
            },
        },
    },
}

_PRICE_MEASUREMENT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["candidate_measurements", "exergy_price_per_mwh_ex"],
    "properties": {
        "case_id": {"type": "string", "default": "measurement-case"},
        "title": {"type": "string", "default": "Physical measurement evaluation"},
        "worlds": {"type": "array", "minItems": 1, "items": _MEASUREMENT_WORLD_SCHEMA},
        "continuous_prior": {
            "type": "object",
            "description": "Optional continuous prior discretized into quantile worlds.",
        },
        "current_channel": _MEASUREMENT_CHANNEL_SCHEMA,
        "candidate_measurements": {
            "type": "array",
            "minItems": 1,
            "items": _MEASUREMENT_CHANNEL_SCHEMA,
        },
        "exergy_price_per_mwh_ex": {
            "type": "number",
            "exclusiveMinimum": 0,
            "description": "Real energy/exergy price in `currency` per MWh_ex.",
        },
        "currency": {"type": "string", "default": "USD"},
        "sink_c": {"type": "number", "default": 20.0},
        "affected_party": {"type": "string", "default": "facility_operator"},
        "current_fidelity": {"type": "string", "enum": list(FIDELITY_TIERS), "default": "F0"},
        "measured_fidelity": {"type": "string", "enum": list(FIDELITY_TIERS), "default": "F2"},
        "horizon_label": {"type": "string", "default": "annual"},
        "guardrails": {
            "type": "object",
            "description": "Named non-compensatory guardrails {name: true | false | null}.",
            "additionalProperties": {"type": ["boolean", "null"]},
        },
    },
}

MEASUREMENT_TOOL_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "price_measurement": _PRICE_MEASUREMENT_SCHEMA,
    "rank_measurement_portfolio": {
        "type": "object",
        "required": ["cases"],
        "properties": {
            "budget_currency": {
                "type": ["number", "null"],
                "minimum": 0,
                "description": "Optional dollar/currency instrumentation budget ceiling.",
            },
            "max_deployments": {
                "type": ["integer", "null"],
                "minimum": 0,
                "description": "Optional Bienstock cardinality cap on deployed assets.",
            },
            "work_budget_units": {
                "type": "integer",
                "minimum": 1,
                "default": 50000,
                "description": "Deterministic integer Branch-and-Bound node budget.",
            },
            "optimizer": {
                "type": "string",
                "enum": ["exact_mckp", "greedy_top1"],
                "default": "exact_mckp",
                "description": "Allocation solver: exact_mckp (default) or legacy greedy_top1.",
            },
            "cases": {
                "type": "array",
                "minItems": 1,
                "items": _PRICE_MEASUREMENT_SCHEMA,
                "description": "Two or more physical measurement cases sharing one currency.",
            },
        },
    },
    "evaluate_resource_bounded_identifiability": {
        "type": "object",
        "required": ["claim", "threshold", "worlds", "budget_steps", "authorized_budget_units"],
        "properties": {
            "case_id": {"type": "string", "default": "rbi-case"},
            "claim": {"type": "string", "description": "Physical or economic claim to verify."},
            "threshold": {"type": "number", "description": "Decision threshold for the claim."},
            "relation": {"type": "string", "enum": list(CLAIM_RELATIONS), "default": "at_least"},
            "currency": {"type": "string", "default": "USD"},
            "sink_c": {"type": "number", "default": 20.0},
            "affected_party": {"type": "string", "default": "decision_maker"},
            "fidelity_tier": {"type": "string", "enum": list(FIDELITY_TIERS), "default": "F2"},
            "authorized_budget_units": {
                "type": "integer",
                "minimum": 0,
                "description": "Authorized integer compute budget ceiling (nodes/steps).",
            },
            "guardrails": {
                "type": "object",
                "additionalProperties": {"type": ["boolean", "null"]},
            },
            "worlds": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["id", "value"],
                    "properties": {
                        "id": {"type": "string"},
                        "description": {"type": "string"},
                        "value": {"type": "number"},
                        "probability": {"type": ["number", "null"], "minimum": 0},
                        "protected_requirement_met": {"type": "boolean", "default": True},
                    },
                },
            },
            "budget_steps": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["budget_units", "channel"],
                    "properties": {
                        "budget_units": {"type": "integer", "minimum": 0},
                        "compute_cost_currency": {"type": "number", "minimum": 0, "default": 0.0},
                        "compute_energy_mwh_ex": {"type": "number", "minimum": 0, "default": 0.0},
                        "description": {"type": "string"},
                        "channel": _MEASUREMENT_CHANNEL_SCHEMA,
                    },
                },
            },
        },
    },
}
