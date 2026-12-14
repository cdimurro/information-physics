"""Starter JSON templates for CLI commands and agent workflows."""

from __future__ import annotations

from typing import Any, Dict, Tuple

from ._schemas_decision import DECISION_TEMPLATES

TEMPLATE_NAMES: Tuple[str, ...] = (
    "account",
    "allocate",
    "bridge-ledger",
    "bridge-match",
    "budget",
    "exergy-voi",
    "identify",
    "measure",
    "passport",
    "policy",
    "project",
    "rbi",
)


def starter_template(name: str) -> Dict[str, Any]:
    """Return a minimal valid JSON payload ready for editing."""
    templates: Dict[str, Dict[str, Any]] = {
        "measure": {
            "case_id": "steam-header-telemetry",
            "title": "Industrial steam header temperature telemetry",
            "currency": "USD",
            "exergy_price_per_mwh_ex": 110.0,
            "sink_c": 20.0,
            "affected_party": "plant_operator",
            "current_fidelity": "F0",
            "measured_fidelity": "F2",
            "guardrails": {"boiler_pressure_limit": True},
            "worlds": [
                {
                    "id": "steam_180C",
                    "description": "saturated 180 C header (high waste if unmatched)",
                    "probability": 0.4,
                    "exergy_destroyed_mwh": 140.0,
                },
                {
                    "id": "steam_260C",
                    "description": "superheated 260 C header",
                    "probability": 0.35,
                    "exergy_destroyed_mwh": 85.0,
                },
                {
                    "id": "steam_340C",
                    "description": "superheated 340 C header",
                    "probability": 0.25,
                    "exergy_destroyed_mwh": 45.0,
                },
            ],
            "current_channel": {"id": "nameplate_only", "description": "F0 nameplate only"},
            "candidate_measurements": [
                {
                    "id": "header_thermocouple",
                    "description": "Calibrated steam-header thermocouple",
                    "accuracy": 0.95,
                    "cost": 1800.0,
                },
                {
                    "id": "full_steam_audit",
                    "description": "Third-party ultrasonic flow + thermal audit",
                    "accuracy": 1.0,
                    "cost": 9500.0,
                },
            ],
        },
        "budget": {
            "budget_currency": 10000.0,
            "cases": [
                {
                    "case_id": "steam-header",
                    "title": "Boiler steam header thermocouple",
                    "currency": "USD",
                    "exergy_price_per_mwh_ex": 110.0,
                    "affected_party": "plant_operator",
                    "worlds": [
                        {"id": "low", "probability": 0.5, "exergy_destroyed_mwh": 140.0},
                        {"id": "high", "probability": 0.5, "exergy_destroyed_mwh": 40.0},
                    ],
                    "candidate_measurements": [
                        {"id": "thermocouple", "accuracy": 0.95, "cost": 1800.0}
                    ],
                },
                {
                    "case_id": "chiller-return",
                    "title": "Data-center cooling loop return sensor",
                    "currency": "USD",
                    "exergy_price_per_mwh_ex": 95.0,
                    "affected_party": "facility_operator",
                    "worlds": [
                        {"id": "warm_loop", "probability": 0.55, "exergy_destroyed_mwh": 480.0},
                        {"id": "cool_loop", "probability": 0.45, "exergy_destroyed_mwh": 240.0},
                    ],
                    "candidate_measurements": [
                        {"id": "return_rtd_array", "accuracy": 0.96, "cost": 6500.0}
                    ],
                },
            ],
        },
        "identify": {
            "claim": "asset clears positive net value under physical and covenant guardrails",
            "threshold": 0.0,
            "relation": "at_least",
            "current_channel_id": "seller_memo",
            "worlds": [
                {
                    "id": "asset_sound",
                    "description": "equipment healthy",
                    "value": 2_000_000.0,
                    "probability": 0.6,
                    "protected_requirement_met": True,
                },
                {
                    "id": "asset_impaired",
                    "description": "hidden capex breaches covenant",
                    "value": -1_000_000.0,
                    "probability": 0.4,
                    "protected_requirement_met": False,
                },
            ],
            "channels": [
                {
                    "id": "seller_memo",
                    "description": "summary memo only",
                    "cost": 0.0,
                    "matrix": {
                        "asset_sound": {"summary_ok": 1.0},
                        "asset_impaired": {"summary_ok": 1.0},
                    },
                },
                {
                    "id": "engineering_inspection",
                    "description": "physical site inspection",
                    "cost": 10_000.0,
                    "matrix": {
                        "asset_sound": {"pass": 0.95, "fail": 0.05},
                        "asset_impaired": {"pass": 0.05, "fail": 0.95},
                    },
                },
            ],
        },
        "project": {
            "p": {"high_grade": 0.6, "low_grade": 0.4},
            "q": {"high_grade": 0.1, "low_grade": 0.9},
            "channel": {
                "id": "xrf_assay",
                "matrix": {
                    "high_grade": {"rich": 0.95, "lean": 0.05},
                    "low_grade": {"rich": 0.05, "lean": 0.95},
                },
            },
        },
        "account": {
            "id": "plant:steam_retrofit",
            "label": "Steam header thermocouple + exergy match",
            "account_type": "intervention_change",
            "affected_party": "plant_operator",
            "unit": "MWh_ex",
            "currency": "USD",
            "fidelity_tier": "F2",
            "dimensions": {
                "exergy_destruction_avoided_mwh_ex": 48.0,
                "entropy_avoided_mj_per_k": 589.46,
                "financial_cash_flow": 3480.0,
            },
            "guardrails": {"boiler_pressure_limit": True, "osha_thermal_safety": True},
        },
        "exergy-voi": {
            "sink_c": 20.0,
            "exergy_price_per_mwh_ex": 110.0,
            "worlds_with_x_dest": [
                {
                    "id": "steam_180C",
                    "description": "180 C header",
                    "value": 30.0,
                    "probability": 0.5,
                    "exergy_destroyed_mwh": 120.0,
                },
                {
                    "id": "steam_300C",
                    "description": "300 C header",
                    "value": 60.0,
                    "probability": 0.5,
                    "exergy_destroyed_mwh": 50.0,
                },
            ],
            "current_channel": {
                "id": "nameplate_only",
                "matrix": {
                    "steam_180C": {"unresolved": 1.0},
                    "steam_300C": {"unresolved": 1.0},
                },
            },
            "candidate_channels": [
                {
                    "id": "thermocouple",
                    "description": "calibrated header sensor",
                    "cost": 1.0,
                    "matrix": {
                        "steam_180C": {"low": 0.95, "high": 0.05},
                        "steam_300C": {"low": 0.05, "high": 0.95},
                    },
                }
            ],
        },
        "bridge-match": {
            "id": "boiler_to_heatpump",
            "label": "Heat pump retrofit",
            "exergy_destroyed_before_mwh": 120.0,
            "exergy_destroyed_after_mwh": 40.0,
            "sink_c": 20.0,
            "source_fx": 0.45,
            "demand_fx": 0.35,
            "fidelity_tier": "F2",
            "protected_threshold_met": True,
        },
        "bridge-ledger": {
            "record_id": "SRC-PLANT-STEAM-01",
            "temperature_basis": "not_stated",
            "exergy_destroyed_mwh": 120.0,
            "accessible_exergy_mwh": 0.0,
            "unit": "MWh",
            "sink_c": 20.0,
            "demand_fx": 0.35,
        },
        "passport": {
            "case_id": "measurement-case-001",
            "title": "Sample Measurement Value Case",
            "accounts": [],
            "provenance": {"source": "illustrative_template"},
        },
        "rbi": {
            "case_id": "grid-congestion-verifier",
            "claim": "dispatch plan clears positive net value under thermal limits",
            "threshold": 0.0,
            "relation": "at_least",
            "currency": "USD",
            "authorized_budget_units": 1000,
            "worlds": [
                {
                    "id": "feasible_high",
                    "value": 120000.0,
                    "probability": 0.5,
                    "protected_requirement_met": True,
                },
                {
                    "id": "marginal_ok",
                    "value": 15000.0,
                    "probability": 0.25,
                    "protected_requirement_met": True,
                },
                {
                    "id": "thermal_breach",
                    "value": -90000.0,
                    "probability": 0.25,
                    "protected_requirement_met": False,
                },
            ],
            "budget_steps": [
                {
                    "budget_units": 0,
                    "compute_cost_currency": 0.0,
                    "compute_energy_mwh_ex": 0.0,
                    "channel": {"id": "blind_B0"},
                },
                {
                    "budget_units": 100,
                    "compute_cost_currency": 250.0,
                    "compute_energy_mwh_ex": 0.02,
                    "channel": {
                        "id": "coarse_B100",
                        "matrix": {
                            "feasible_high": {"clear": 1.0},
                            "marginal_ok": {"ambiguous": 1.0},
                            "thermal_breach": {"ambiguous": 1.0},
                        },
                    },
                },
                {
                    "budget_units": 1000,
                    "compute_cost_currency": 1500.0,
                    "compute_energy_mwh_ex": 0.15,
                    "channel": {"id": "exact_B1000", "accuracy": 1.0},
                },
            ],
        },
    }
    if name in DECISION_TEMPLATES:
        return DECISION_TEMPLATES[name]
    if name not in templates:
        raise KeyError(f"unknown template {name!r}; choose from {TEMPLATE_NAMES}")
    return templates[name]
