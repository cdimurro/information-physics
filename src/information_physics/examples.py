"""Four flagship domain-diverse v1.1 examples covering all 6 Information Physics tools."""

from __future__ import annotations

from typing import Any, Dict, List

from .exergy_bridge import from_exergy_ledger_record


def _underwriting_case() -> Dict[str, Any]:
    """Flagship 1: Credit / asset underwriting with F0 blindness and non-compensatory covenant."""
    return {
        "id": "underwriting-industrial-loan",
        "title": "Industrial Facility Underwriting under Unverified Collateral",
        "currency": "USD",
        "horizon": "3y",
        "decision_party": "lender",
        "case_limits": {"environmental_clearance": "pass"},
        "worlds": [
            {
                "id": "impaired_collateral",
                "label": "Deferred maintenance & hidden liability",
                "probability": 0.35,
                "fidelity": "F0",
            },
            {
                "id": "sound_collateral",
                "label": "Sound collateral & verified cashflow",
                "probability": 0.65,
                "fidelity": "F0",
            },
        ],
        "current_channel": {
            "id": "borrower_summary",
            "kind": "current",
            "observes": {"mode": "blind"},
        },
        "candidate_channels": [
            {
                "id": "independent_engineering_audit",
                "label": "Independent site & collateral engineering audit",
                "kind": "candidate",
                "cost": {"amount": 25000, "currency": "USD"},
                "observes": {
                    "mode": "partition",
                    "groups": {
                        "audit_red_flag": ["impaired_collateral"],
                        "audit_clear": ["sound_collateral"],
                    },
                },
            }
        ],
        "actions": [
            {
                "id": "decline_loan",
                "label": "Decline facility (baseline)",
                "is_baseline": True,
                "capital": 0.0,
                "outcomes_by_world": {"impaired_collateral": [], "sound_collateral": []},
            },
            {
                "id": "fund_senior_loan",
                "label": "Fund $1M senior secured facility",
                "capital": 1_000_000.0,
                "outcomes_by_world": {
                    "impaired_collateral": [
                        {
                            "party": "lender",
                            "kind": "change",
                            "capture": {
                                "amount": 650_000.0,
                                "currency": "USD",
                                "mechanism": "recovery_value",
                            },
                            "limits": {"dscr_covenant": "breach"},
                        },
                        {
                            "party": "local_workforce",
                            "kind": "change",
                            "real": [
                                {
                                    "metric": "jobs_retained",
                                    "amount": 10,
                                    "unit": "FTE",
                                    "fidelity": "F1",
                                    "direction": "higher_is_better",
                                }
                            ],
                        },
                    ],
                    "sound_collateral": [
                        {
                            "party": "lender",
                            "kind": "change",
                            "capture": {
                                "amount": 1_240_000.0,
                                "currency": "USD",
                                "mechanism": "principal_and_interest",
                            },
                            "limits": {"dscr_covenant": "pass"},
                        },
                        {
                            "party": "local_workforce",
                            "kind": "change",
                            "real": [
                                {
                                    "metric": "jobs_retained",
                                    "amount": 85,
                                    "unit": "FTE",
                                    "fidelity": "F2",
                                    "direction": "higher_is_better",
                                }
                            ],
                        },
                    ],
                },
            },
        ],
    }


def _capture_gap_audit() -> Dict[str, Any]:
    """Flagship 2: Watershed restoration Capture Gap & multi-claim Attribution Closure."""
    return {
        "id": "watershed-capture-gap",
        "title": "Watershed Restoration Capture Gap & Credit Overissuance Audit",
        "capture": {
            "amount": {"low": 180_000, "high": 220_000},
            "unit": "USD",
            "period": "2026",
            "basis": "real_2026",
            "exclusivity_verified": True,
            "fidelity": "F2",
        },
        "attributed_value": {
            "amount": {"low": 410_000, "high": 520_000},
            "unit": "USD",
            "period": "2026",
            "basis": "real_2026",
            "exclusivity_verified": True,
            "fidelity": "F2",
        },
        "consequence": {
            "amount": {"low": 9_500, "high": 10_500},
            "unit": "tCO2e",
            "metric": "verified_sequestration",
            "period": "2026",
            "fidelity": "F2",
        },
        "claims": [
            {
                "id": "municipality_claim",
                "party": "municipality",
                "amount": 6_000,
                "unit": "tCO2e",
                "period": "2026",
                "fidelity": "F2",
            },
            {
                "id": "corporate_sponsor_claim",
                "party": "corporate_sponsor",
                "amount": 5_800,
                "unit": "tCO2e",
                "period": "2026",
                "fidelity": "F2",
            },
        ],
    }


def _fund_portfolio() -> Dict[str, Any]:
    """Flagship 3: Multi-case MCKP fund allocation (exact MCKP beats greedy + limit quarantine)."""

    def _simple_case(
        cid: str, title: str, cap: float, gross: float, permit: str = "pass"
    ) -> Dict[str, Any]:
        return {
            "id": cid,
            "title": title,
            "currency": "USD",
            "horizon": "1y",
            "decision_party": "fund",
            "case_limits": {"permit": permit},
            "worlds": [{"id": "base", "probability": 1.0, "fidelity": "F2"}],
            "actions": [
                {
                    "id": "skip",
                    "is_baseline": True,
                    "capital": 0.0,
                    "outcomes_by_world": {"base": []},
                },
                {
                    "id": "fund_project",
                    "capital": cap,
                    "outcomes_by_world": {
                        "base": [
                            {
                                "party": "fund",
                                "kind": "change",
                                "capture": {
                                    "amount": gross,
                                    "currency": "USD",
                                    "mechanism": "net_proceeds",
                                },
                                "real": [
                                    {
                                        "metric": "reliability_hours_gained",
                                        "amount": cap / 100.0,
                                        "unit": "hours",
                                        "fidelity": "F2",
                                        "direction": "higher_is_better",
                                    }
                                ],
                            }
                        ]
                    },
                },
            ],
        }

    # Budget=100k: Greedy picks A (ratio 1.15, cost 60k, net 69k) leaving 40k unused -> total 69k.
    # Exact MCKP picks B + C (cost 50k + 50k = 100k, net 55k + 55k = 110k) -> VoC gain = +41k!
    # Case D has permit='unverified' -> automatically quarantined!
    return {
        "budget_currency": 100_000.0,
        "max_projects": 2,
        "capital_basis": "expected",
        "cases": [
            _simple_case("proj-a", "High-ratio single project", 60_000.0, 129_000.0),
            _simple_case("proj-b", "Balanced infrastructure B", 50_000.0, 105_000.0),
            _simple_case("proj-c", "Balanced infrastructure C", 50_000.0, 105_000.0),
            _simple_case(
                "proj-d-blocked",
                "Unpermitted expansion (quarantined)",
                30_000.0,
                180_000.0,
                permit="unverified",
            ),
        ],
    }


def _exergy_retrofit_case() -> Dict[str, Any]:
    """Flagship 4: Industrial waste-heat retrofit via Exergy Lab companion bridge."""
    return from_exergy_ledger_record(
        {
            "record_id": "kiln-exhaust-01",
            "temperature_basis": "not_stated",
            "thermal_energy_mwh": 12_000.0,
        },
        exergy_price_per_mwh=95.0,
        retrofit_capital=180_000.0,
        sensor_cost=10_000.0,
    )


EXAMPLES: Dict[str, Dict[str, Any]] = {
    "underwriting": {
        "kind": "evaluate_case",
        "summary": "Credit underwriting under F0 blindness with non-compensatory covenant.",
        "payload": _underwriting_case(),
    },
    "capture-gap": {
        "kind": "audit_capture_gap",
        "summary": "Watershed restoration Capture Gap and multi-claim Attribution Closure audit.",
        "payload": _capture_gap_audit(),
    },
    "fund-portfolio": {
        "kind": "allocate_portfolio",
        "summary": "Exact MCKP fund allocation beating greedy while quarantining blocked cases.",
        "payload": _fund_portfolio(),
    },
    "exergy-retrofit": {
        "kind": "evaluate_case",
        "summary": "Exergy Lab Layer-5 companion bridge: F0 kiln exhaust retrofit screening.",
        "payload": _exergy_retrofit_case(),
    },
}


def list_examples() -> List[Dict[str, str]]:
    """Return metadata for the 4 flagship v1.1 examples."""
    return [
        {"name": name, "kind": spec["kind"], "summary": spec["summary"]}
        for name, spec in EXAMPLES.items()
    ]


def get_example(name: str) -> Dict[str, Any]:
    """Return one flagship example specification by name."""
    if name not in EXAMPLES:
        raise KeyError(f"unknown example {name!r}; expected one of {sorted(EXAMPLES)}")
    return dict(EXAMPLES[name])
