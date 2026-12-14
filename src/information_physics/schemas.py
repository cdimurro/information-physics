"""JSON Schemas shared by the CLI and MCP server.

Single source of truth so AI agents and CLI users see exact nested field names,
enum values, and parameter descriptions without trial and error.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

from ._schemas_decision import DECISION_TOOL_SCHEMAS
from ._schemas_measurement import MEASUREMENT_TOOL_SCHEMAS
from ._templates import starter_template
from .accounts import ACCOUNT_TYPES, FIDELITY_TIERS, VALUE_DIMENSIONS
from .identification import CLAIM_RELATIONS

_WORLD_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "value"],
    "properties": {
        "id": {"type": "string", "description": "Unique physical world-state identifier."},
        "description": {"type": "string", "description": "Plain-English physical state."},
        "value": {
            "type": "number",
            "description": "Net economic payoff (currency or MWh_ex) if acting in this world.",
        },
        "probability": {
            "type": ["number", "null"],
            "minimum": 0,
            "description": "Prior probability weight (auto-normalized; equal if omitted).",
        },
        "protected_requirement_met": {
            "type": "boolean",
            "default": True,
            "description": "Whether hard safety, covenant, or compliance guardrails hold.",
        },
        "exergy_destroyed_mwh": {
            "type": ["number", "null"],
            "minimum": 0,
            "description": "Exergy destruction in MWh_ex (needed for exergy VoI).",
        },
    },
}

_CHANNEL_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "matrix"],
    "properties": {
        "id": {"type": "string", "description": "Unique measurement or disclosure channel ID."},
        "description": {"type": "string", "description": "Sensor, audit, assay, or disclosure."},
        "cost": {
            "type": "number",
            "minimum": 0,
            "default": 0.0,
            "description": "Cost to deploy the channel (payoff currency or MWh_ex).",
        },
        "matrix": {
            "type": "object",
            "description": "Row-stochastic map {world_id: {signal_id: P(signal|world)}}.",
            "additionalProperties": {
                "type": "object",
                "additionalProperties": {"type": "number", "minimum": 0, "maximum": 1},
            },
        },
    },
}

_DIMENSIONS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "description": "Separate vector dimensions; never summed into one scalar.",
    "properties": {name: {"type": "number"} for name in VALUE_DIMENSIONS},
    "additionalProperties": False,
}

_ACCOUNT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "label", "account_type", "affected_party", "fidelity_tier"],
    "properties": {
        "id": {"type": "string"},
        "label": {"type": "string"},
        "account_type": {"type": "string", "enum": list(ACCOUNT_TYPES)},
        "affected_party": {
            "type": "string",
            "description": "Counterparty (e.g. equity_investor, senior_lender, operator).",
        },
        "fidelity_tier": {
            "type": "string",
            "enum": list(FIDELITY_TIERS),
            "description": "F0=unstated, F1=unverified, F2=declared with method, F3=verified.",
        },
        "unit": {"type": "string", "default": "MWh_ex"},
        "currency": {
            "type": ["string", "null"],
            "description": "Optional ISO currency code (e.g. 'USD') for financial_cash_flow.",
        },
        "dimensions": _DIMENSIONS_SCHEMA,
        "protected_threshold_met": {
            "type": ["boolean", "null"],
            "description": "Must be explicitly true for admissibility; false/null blocks go.",
        },
        "guardrails": {
            "type": "object",
            "description": "Named non-compensatory guardrails {name: true|false|null}.",
            "additionalProperties": {"type": ["boolean", "null"]},
        },
        "notes": {"type": "array", "items": {"type": "string"}},
    },
}

TOOL_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "evaluate_channel_identification": {
        "type": "object",
        "required": ["claim", "threshold", "worlds", "channels", "current_channel_id"],
        "properties": {
            "claim": {"type": "string", "description": "Asset, commodity, or project claim."},
            "threshold": {"type": "number", "description": "Threshold for the claim."},
            "relation": {
                "type": "string",
                "enum": list(CLAIM_RELATIONS),
                "default": "at_least",
                "description": "Comparison direction: 'at_least' (default) or 'at_most'.",
            },
            "current_channel_id": {"type": "string", "description": "Baseline channel ID."},
            "worlds": {"type": "array", "minItems": 1, "items": _WORLD_SCHEMA},
            "channels": {"type": "array", "minItems": 1, "items": _CHANNEL_SCHEMA},
        },
    },
    "compute_channel_projection": {
        "type": "object",
        "required": ["p", "q", "channel"],
        "properties": {
            "p": {
                "type": "object",
                "description": "First world distribution {world_id: probability}.",
                "additionalProperties": {"type": "number", "minimum": 0},
            },
            "q": {
                "type": "object",
                "description": "Second world distribution {world_id: probability}.",
                "additionalProperties": {"type": "number", "minimum": 0},
            },
            "channel": _CHANNEL_SCHEMA,
        },
    },
    "build_real_value_account": _ACCOUNT_SCHEMA,
    "summarize_account_portfolio": {
        "type": "object",
        "required": ["accounts"],
        "properties": {
            "accounts": {
                "type": "array",
                "description": "Account specifications (same fields as build_real_value_account).",
                "items": _ACCOUNT_SCHEMA,
            }
        },
    },
    "value_of_exergy_information": {
        "type": "object",
        "required": ["worlds_with_x_dest", "current_channel"],
        "properties": {
            "worlds_with_x_dest": {
                "type": "array",
                "minItems": 1,
                "description": "Worlds with `exergy_destroyed_mwh` specified.",
                "items": _WORLD_SCHEMA,
            },
            "current_channel": _CHANNEL_SCHEMA,
            "candidate_channels": {
                "type": "array",
                "items": _CHANNEL_SCHEMA,
                "description": "Candidate sensors/audits with `cost` in MWh_ex.",
            },
            "sink_c": {"type": "number", "default": 20.0, "description": "Sink T0 in Celsius."},
            "exergy_price_per_mwh_ex": {
                "type": ["number", "null"],
                "minimum": 0,
                "description": "Optional price per MWh_ex for non-blended monetary equivalents.",
            },
        },
    },
    "bridge_exergy_match": {
        "type": "object",
        "required": ["match"],
        "properties": {
            "match": {
                "type": "object",
                "description": "Exergy Match payload with avoided or before/after destruction.",
                "properties": {
                    "id": {"type": "string"},
                    "label": {"type": "string"},
                    "exergy_destruction_avoided_mwh": {"type": "number"},
                    "exergy_destroyed_before_mwh": {"type": "number"},
                    "exergy_destroyed_after_mwh": {"type": "number"},
                    "sink_c": {"type": "number", "default": 20.0},
                    "source_fx": {"type": "number"},
                    "demand_fx": {"type": "number"},
                    "affected_party": {"type": "string"},
                    "fidelity_tier": {"type": "string", "enum": list(FIDELITY_TIERS)},
                    "protected_threshold_met": {"type": ["boolean", "null"]},
                },
            }
        },
    },
    "bridge_exergy_ledger_record": {
        "type": "object",
        "required": ["record"],
        "properties": {
            "record": {
                "type": "object",
                "description": "An exergy-ledger energy, material, or biosphere row.",
                "properties": {
                    "record_id": {"type": "string"},
                    "temperature_basis": {"type": "string"},
                    "fidelity_tier": {"type": "string", "enum": list(FIDELITY_TIERS)},
                    "source_c": {"type": "number"},
                    "source_c_min": {"type": "number"},
                    "source_c_max": {"type": "number"},
                    "exergy_destroyed_mwh": {"type": "number"},
                    "accessible_exergy_mwh": {"type": "number"},
                    "material_circularity_mwh": {"type": "number"},
                    "unit": {"type": "string"},
                    "affected_party": {"type": "string"},
                    "protected_threshold_met": {"type": ["boolean", "null"]},
                },
            },
            "sink_c": {"type": "number", "default": 20.0},
            "demand_fx": {"type": "number", "default": 0.5},
        },
    },
    "export_value_case": {
        "type": "object",
        "required": ["case_id", "title"],
        "properties": {
            "case_id": {"type": "string"},
            "title": {"type": "string"},
            "accounts": {"type": "array", "items": _ACCOUNT_SCHEMA},
            "identification": {"type": ["object", "null"]},
            "exergy_value_of_information": {"type": ["object", "null"]},
            "provenance": {"type": "object"},
        },
    },
    "verify_value_case": {
        "type": "object",
        "required": ["passport"],
        "properties": {
            "passport": {
                "type": "object",
                "description": "Value Case passport returned by export_value_case.",
                "required": ["schema", "digest"],
                "properties": {
                    "schema": {"type": "string"},
                    "digest": {"type": "string"},
                    "case_id": {"type": "string"},
                    "title": {"type": "string"},
                    "accounts": {"type": "array", "items": {"type": "object"}},
                    "provenance": {"type": "object"},
                },
            }
        },
    },
    "list_worked_examples": {"type": "object", "properties": {}},
    "run_worked_example": {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": {"type": "string", "description": "Example ID from list_worked_examples."}
        },
    },
}

TOOL_SCHEMAS.update(MEASUREMENT_TOOL_SCHEMAS)
TOOL_SCHEMAS.update(DECISION_TOOL_SCHEMAS)

CLI_SCHEMA_MAP: Dict[str, str] = {
    "policy": "evaluate_decision_policy",
    "allocate": "allocate_decision_portfolio",
    "measure": "price_measurement",
    "budget": "rank_measurement_portfolio",
    "identify": "evaluate_channel_identification",
    "project": "compute_channel_projection",
    "account": "build_real_value_account",
    "exergy-voi": "value_of_exergy_information",
    "bridge-match": "bridge_exergy_match",
    "bridge-ledger": "bridge_exergy_ledger_record",
    "passport": "export_value_case",
    "rbi": "evaluate_resource_bounded_identifiability",
}

SCHEMA_NAMES: Tuple[str, ...] = tuple(sorted(CLI_SCHEMA_MAP))


def get_schema(name: str) -> Dict[str, Any]:
    """Return the JSON Schema for a CLI command or MCP tool name."""
    key = CLI_SCHEMA_MAP.get(name, name)
    if key not in TOOL_SCHEMAS:
        raise KeyError(f"unknown schema {name!r}; choose from {SCHEMA_NAMES}")
    return TOOL_SCHEMAS[key]


__all__ = ["CLI_SCHEMA_MAP", "SCHEMA_NAMES", "TOOL_SCHEMAS", "get_schema", "starter_template"]
