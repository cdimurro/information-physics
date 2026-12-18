"""JSON Schemas and starter templates for closed-loop decision policies and portfolios."""

from __future__ import annotations

from typing import Any, Dict

from ._schemas_measurement import _MEASUREMENT_CHANNEL_SCHEMA
from .accounts import FIDELITY_TIERS

_DECISION_OPTION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "financial_payoff_by_world"],
    "properties": {
        "id": {"type": "string", "description": "Unique action or intervention ID."},
        "label": {"type": "string", "description": "Plain-English option label."},
        "description": {"type": "string"},
        "upfront_cost_currency": {
            "type": "number",
            "minimum": 0,
            "default": 0.0,
            "description": "Capital outlay required in `currency` to execute this option.",
        },
        "financial_payoff_by_world": {
            "type": "object",
            "description": "Gross financial return/savings {world_id: amount} in `currency`.",
            "additionalProperties": {"type": "number"},
        },
        "exergy_avoided_by_world": {
            "type": "object",
            "description": "Optional avoided exergy destruction {world_id: MWh_ex}.",
            "additionalProperties": {"type": "number"},
        },
        "affected_party": {"type": "string", "default": "decision_maker"},
        "is_safe_fallback": {
            "type": "boolean",
            "default": False,
            "description": "True only for a no-change baseline with zero incremental cost and "
            "payoff, no avoided exergy and no affected-party changes.",
        },
        "guardrails": {
            "type": "object",
            "additionalProperties": {"type": ["boolean", "null"]},
        },
        "guardrails_by_world": {
            "type": "object",
            "description": "Additional checks by option and world, never an override of a "
            "world-level or case-level protection.",
            "additionalProperties": {
                "type": "object",
                "additionalProperties": {"type": ["boolean", "null"]},
            },
        },
        "externalities_by_world": {
            "type": "object",
            "description": "Optional {world_id: {party: {dimension: value}}} unpriced effects.",
        },
    },
}

_EVALUATE_POLICY_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["options"],
    "properties": {
        "case_id": {"type": "string", "default": "decision-case"},
        "title": {"type": "string", "default": "Real-value decision evaluation"},
        "currency": {"type": "string", "default": "USD"},
        "sink_c": {"type": "number", "default": 20.0},
        "horizon_label": {"type": "string", "default": "project"},
        "current_fidelity": {"type": "string", "enum": list(FIDELITY_TIERS), "default": "F0"},
        "verified_fidelity": {"type": "string", "enum": list(FIDELITY_TIERS), "default": "F2"},
        "case_guardrails": {
            "type": "object",
            "description": "Named requirements that gate the case: true only with verified "
            "passing evidence, false for a breach, null for unresolved or missing approval. "
            "Include known unresolved requirements explicitly. A favorable inspection signal "
            "or another passed requirement does not replace the required approval.",
            "additionalProperties": {"type": ["boolean", "null"]},
        },
        "worlds": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["id"],
                "properties": {
                    "id": {"type": "string"},
                    "description": {"type": "string"},
                    "probability": {"type": ["number", "null"], "minimum": 0},
                    "protected_requirement_met": {
                        "type": ["boolean", "null"],
                        "default": True,
                        "description": "False or null vetoes interventions while this world "
                        "is possible, independently of other checks. Do not encode an unresolved "
                        "case-wide approval as an assumed pass in hypothetical worlds.",
                    },
                },
            },
        },
        "options": {"type": "array", "minItems": 1, "items": _DECISION_OPTION_SCHEMA},
        "checks": {
            "type": "array",
            "description": "Optional sensors, assays, audits, or simulations to evaluate. "
            "Supply the actual cost and evidence-supported likelihoods. Signals do not grant "
            "permits or change case guardrail status.",
            "items": _MEASUREMENT_CHANNEL_SCHEMA,
        },
        "current_channel": _MEASUREMENT_CHANNEL_SCHEMA,
        "continuous_prior": {
            "type": "object",
            "description": "Optional continuous prior auto-discretized into quantile worlds.",
        },
    },
}

DECISION_TOOL_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "evaluate_decision_policy": _EVALUATE_POLICY_SCHEMA,
    "allocate_decision_portfolio": {
        "type": "object",
        "required": ["projects"],
        "properties": {
            "budget_currency": {"type": ["number", "null"], "minimum": 0},
            "max_projects": {"type": ["integer", "null"], "minimum": 0},
            "capital_basis": {
                "type": "string",
                "enum": ["expected", "worst_case_peak"],
                "default": "expected",
            },
            "work_budget_units": {"type": "integer", "minimum": 1, "default": 50000},
            "optimizer": {
                "type": "string",
                "enum": ["exact_mckp", "greedy_top1"],
                "default": "exact_mckp",
            },
            "discount_rate": {"type": "number", "minimum": 0, "default": 0.0},
            "periods": {
                "type": "array",
                "description": "Optional sequential capex budget periods for phased MCKP.",
                "items": {"type": "object"},
            },
            "projects": {"type": "array", "minItems": 1, "items": _EVALUATE_POLICY_SCHEMA},
        },
    },
}

DECISION_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "policy": {
        "case_id": "steam-retrofit-decision",
        "title": "Industrial boiler heat-pump vs. economizer retrofit",
        "currency": "USD",
        "horizon_label": "5-year",
        "worlds": [
            {"id": "steam_180C", "description": "saturated 180 C header", "probability": 0.45},
            {"id": "steam_260C", "description": "mid-grade 260 C header", "probability": 0.35},
            {
                "id": "steam_340C",
                "description": "high-temp 340 C header (exceeds HP discharge limit)",
                "probability": 0.20,
            },
        ],
        "options": [
            {
                "id": "keep_existing",
                "label": "Keep existing steam header",
                "upfront_cost_currency": 0.0,
                "is_safe_fallback": True,
                "financial_payoff_by_world": {
                    "steam_180C": 0.0,
                    "steam_260C": 0.0,
                    "steam_340C": 0.0,
                },
                "exergy_avoided_by_world": {
                    "steam_180C": 0.0,
                    "steam_260C": 0.0,
                    "steam_340C": 0.0,
                },
            },
            {
                "id": "install_economizer",
                "label": "Install flue-gas economizer",
                "upfront_cost_currency": 65000.0,
                "financial_payoff_by_world": {
                    "steam_180C": 95000.0,
                    "steam_260C": 140000.0,
                    "steam_340C": 135000.0,
                },
                "exergy_avoided_by_world": {
                    "steam_180C": 80.0,
                    "steam_260C": 145.0,
                    "steam_340C": 130.0,
                },
            },
            {
                "id": "install_heat_pump",
                "label": "Install industrial heat pump",
                "upfront_cost_currency": 150000.0,
                "financial_payoff_by_world": {
                    "steam_180C": 320000.0,
                    "steam_260C": 185000.0,
                    "steam_340C": 90000.0,
                },
                "exergy_avoided_by_world": {
                    "steam_180C": 310.0,
                    "steam_260C": 160.0,
                    "steam_340C": 40.0,
                },
                "guardrails_by_world": {
                    "steam_180C": {"compressor_discharge_limit": True},
                    "steam_260C": {"compressor_discharge_limit": True},
                    "steam_340C": {"compressor_discharge_limit": False},
                },
            },
        ],
        "checks": [
            {
                "id": "header_thermocouple_audit",
                "description": "Calibrated steam-header temperature audit",
                "accuracy": 1.0,
                "cost": 2200.0,
            }
        ],
    },
    "allocate": {
        "budget_currency": 200000.0,
        "max_projects": 2,
        "capital_basis": "expected",
        "projects": [
            {
                "case_id": "boiler-retrofit",
                "title": "Boiler economizer vs. heat pump",
                "currency": "USD",
                "worlds": [
                    {"id": "low_T", "probability": 0.5},
                    {"id": "high_T", "probability": 0.5},
                ],
                "options": [
                    {
                        "id": "status_quo",
                        "label": "Status quo",
                        "upfront_cost_currency": 0.0,
                        "is_safe_fallback": True,
                        "financial_payoff_by_world": {"low_T": 0.0, "high_T": 0.0},
                    },
                    {
                        "id": "economizer",
                        "label": "Economizer",
                        "upfront_cost_currency": 60000.0,
                        "financial_payoff_by_world": {"low_T": 95000.0, "high_T": 135000.0},
                        "exergy_avoided_by_world": {"low_T": 80.0, "high_T": 130.0},
                    },
                    {
                        "id": "heat_pump",
                        "label": "Industrial heat pump",
                        "upfront_cost_currency": 140000.0,
                        "financial_payoff_by_world": {"low_T": 310000.0, "high_T": 110000.0},
                        "exergy_avoided_by_world": {"low_T": 290.0, "high_T": 70.0},
                    },
                ],
                "checks": [{"id": "temp_audit", "accuracy": 1.0, "cost": 2000.0}],
            },
            {
                "case_id": "cooling-upgrade",
                "title": "Data-center free-cooling valve upgrade",
                "currency": "USD",
                "worlds": [
                    {"id": "warm_loop", "probability": 0.6},
                    {"id": "cool_loop", "probability": 0.4},
                ],
                "options": [
                    {
                        "id": "status_quo",
                        "label": "Status quo",
                        "upfront_cost_currency": 0.0,
                        "is_safe_fallback": True,
                        "financial_payoff_by_world": {"warm_loop": 0.0, "cool_loop": 0.0},
                    },
                    {
                        "id": "valve_controls",
                        "label": "Smart bypass valve + controls",
                        "upfront_cost_currency": 85000.0,
                        "financial_payoff_by_world": {"warm_loop": 210000.0, "cool_loop": 130000.0},
                        "exergy_avoided_by_world": {"warm_loop": 240.0, "cool_loop": 120.0},
                    },
                ],
            },
        ],
    },
}
