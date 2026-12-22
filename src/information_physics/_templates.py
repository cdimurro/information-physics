"""Minimal runnable starter JSON templates for the 10 MCP tools."""

from __future__ import annotations

from typing import Any, Dict

TEMPLATES: Dict[str, Dict[str, Any]] = {
    "audit_evidence": {
        "worlds": [
            {"id": "low_quality", "probability": 0.4, "facts": {"yield": 0.8}},
            {"id": "high_quality", "probability": 0.6, "facts": {"yield": 1.6}},
        ],
        "current_channel": {
            "id": "unverified_disclosure",
            "kind": "current",
            "observes": {"mode": "blind"},
        },
        "candidate_channels": [
            {
                "id": "site_audit",
                "kind": "candidate",
                "cost": {"amount": 5000, "currency": "USD"},
                "budget_units": 100,
                "observes": {"mode": "accuracy", "value": 0.9},
            }
        ],
        "claim": {
            "value_by_world": {"low_quality": 0.8, "high_quality": 1.6},
            "threshold": 1.0,
            "relation": "at_least",
        },
        "authorized_budget_units": 100,
    },
    "evaluate_case": {
        "id": "starter-case",
        "title": "Starter Commitment Case",
        "currency": "USD",
        "horizon": "1y",
        "decision_party": "operator",
        "case_limits": {"permit_approved": "pass"},
        "worlds": [
            {"id": "adverse", "probability": 0.4},
            {"id": "favorable", "probability": 0.6},
        ],
        "current_channel": {"id": "f0_blind", "kind": "current", "observes": {"mode": "blind"}},
        "candidate_channels": [
            {
                "id": "field_test",
                "kind": "candidate",
                "cost": {"amount": 5000, "currency": "USD"},
                "observes": {"mode": "accuracy", "value": 0.95},
            }
        ],
        "actions": [
            {
                "id": "wait",
                "is_baseline": True,
                "capital": 0,
                "outcomes_by_world": {"adverse": [], "favorable": []},
            },
            {
                "id": "commit",
                "capital": 100000,
                "outcomes_by_world": {
                    "adverse": [
                        {
                            "party": "operator",
                            "kind": "change",
                            "capture": {
                                "amount": 30000,
                                "currency": "USD",
                                "mechanism": "net_cashflow",
                            },
                            "limits": {"safety_spec": "breach"},
                        }
                    ],
                    "favorable": [
                        {
                            "party": "operator",
                            "kind": "change",
                            "capture": {
                                "amount": 180000,
                                "currency": "USD",
                                "mechanism": "net_cashflow",
                            },
                            "limits": {"safety_spec": "pass"},
                        }
                    ],
                },
            },
        ],
    },
    "audit_capture_gap": {
        "id": "starter-gap",
        "capture": {
            "amount": {"low": 40000, "high": 55000},
            "unit": "USD",
            "period": "2026",
            "fidelity": "F2",
        },
        "attributed_value": {
            "amount": {"low": 80000, "high": 110000},
            "unit": "USD",
            "period": "2026",
            "fidelity": "F2",
        },
        "consequence": {
            "amount": {"low": 900, "high": 1100},
            "unit": "tCO2e",
            "metric": "abatement",
            "period": "2026",
            "fidelity": "F2",
        },
        "claims": [
            {
                "id": "issuer_a",
                "party": "sponsor_a",
                "amount": 700,
                "unit": "tCO2e",
                "period": "2026",
                "fidelity": "F2",
            },
            {
                "id": "issuer_b",
                "party": "sponsor_b",
                "amount": 550,
                "unit": "tCO2e",
                "period": "2026",
                "fidelity": "F2",
            },
        ],
    },
}

_UPGRADE_CASE: Dict[str, Any] = {
    "id": "starter-upgrade",
    "currency": "USD",
    "decision_party": "operator",
    "worlds": [{"id": "base", "probability": 1.0}],
    "actions": [
        {"id": "wait", "is_baseline": True, "capital": 0, "outcomes_by_world": {"base": []}},
        {
            "id": "upgrade",
            "capital": 40000,
            "outcomes_by_world": {
                "base": [
                    {
                        "party": "operator",
                        "kind": "change",
                        "capture": {"amount": 70000, "currency": "USD"},
                    }
                ]
            },
        },
    ],
}
TEMPLATES["allocate_portfolio"] = {
    "budget_currency": 150000,
    "max_projects": 2,
    "capital_basis": "expected",
    "cases": [TEMPLATES["evaluate_case"], _UPGRADE_CASE],
}
TEMPLATES["seal_passport"] = {
    "kind": "audit_capture_gap",
    "input": TEMPLATES["audit_capture_gap"],
}
# A small breach tolerance, so a good enough check can unlock the commitment and has a price.
_PRICED_CASE: Dict[str, Any] = {
    **TEMPLATES["evaluate_case"],
    "limit_policies": {"safety_spec": {"max_breach_probability": 0.05}},
}
TEMPLATES["price_measurement"] = {"case": _PRICED_CASE, "channel_id": "field_test"}
TEMPLATES["rank_measurements"] = {
    "case": {
        **_PRICED_CASE,
        "candidate_channels": [
            *_PRICED_CASE["candidate_channels"],
            {
                "id": "desk_review",
                "kind": "candidate",
                "cost": {"amount": 1000, "currency": "USD"},
                "observes": {"mode": "accuracy", "value": 0.7},
            },
        ],
    }
}
TEMPLATES["value_exergy_match"] = {
    "ledger_record": {
        "record_id": "starter-kiln",
        "thermal_energy_mwh": 12000,
        "source_c": 350,
        "temperature_basis": "measured",
    },
    "exergy_price_per_mwh": 60,
    "retrofit_capital": 120000,
    "sensor_cost": 8000,
}
