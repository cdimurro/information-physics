"""Tests for Tool 3 (allocate_portfolio), phased portfolios, and Tool 4 (audit_capture_gap)."""

from __future__ import annotations

import itertools
import math

import pytest

from information_physics import ValidationError, allocate_portfolio, audit_capture_gap, get_example


def test_allocate_portfolio_exact_mckp_beats_greedy_and_quarantines_blocked():
    res = allocate_portfolio(get_example("fund-portfolio")["payload"])
    funded_ids = [item["case_id"] for item in res["funded_commitments"]]
    assert funded_ids == ["proj-b", "proj-c"]
    assert [q["case_id"] for q in res["quarantined_blocked_by_limit"]] == ["proj-d-blocked"]
    opt = res["portfolio_optimum"]
    assert opt["exact_optimum_certified"] is True
    assert math.isclose(opt["optimal_incremental_net_currency"], 110_000.0)
    assert math.isclose(opt["greedy_baseline_currency"], 69_000.0)
    assert math.isclose(opt["voc_gain_over_greedy_currency"], 41_000.0)
    assert opt["supporting_lemmas"] == [
        "dominance_pruning_exact",
        "relaxation_certificate_exact",
        "voc_nonnegative",
    ]


def test_allocate_portfolio_rejects_interval_decision_capture():
    iv_case = {
        "id": "iv",
        "decision_party": "fund",
        "worlds": [{"id": "w", "probability": 1.0}],
        "actions": [
            {
                "id": "a",
                "capital": 10.0,
                "outcomes_by_world": {
                    "w": [
                        {
                            "party": "fund",
                            "kind": "change",
                            "capture": {"amount": {"low": 20.0, "high": 30.0}, "currency": "USD"},
                        }
                    ]
                },
            }
        ],
    }
    with pytest.raises(ValidationError, match="scalar"):
        allocate_portfolio({"cases": [iv_case], "budget_currency": 100.0})


def test_allocate_portfolio_matches_bruteforce_and_supports_peak_and_phased_periods():
    def _mk(cid, tiers):
        actions = [
            {"id": "skip", "is_baseline": True, "capital": 0.0, "outcomes_by_world": {"w": []}}
        ]
        for tid, cap, gross in tiers:
            actions.append(
                {
                    "id": tid,
                    "capital": cap,
                    "outcomes_by_world": {
                        "w": [
                            {
                                "party": "fund",
                                "kind": "change",
                                "capture": {"amount": gross, "currency": "USD"},
                                "real": [
                                    {
                                        "metric": "units_saved",
                                        "amount": cap,
                                        "unit": "units",
                                        "fidelity": "F2",
                                    }
                                ],
                            }
                        ]
                    },
                }
            )
        return {
            "id": cid,
            "decision_party": "fund",
            "worlds": [{"id": "w", "probability": 1.0}],
            "actions": actions,
        }

    specs = [
        ("c1", [("t1", 30.0, 68.0), ("t2", 70.0, 148.0)]),
        ("c2", [("t1", 40.0, 86.0), ("t2", 60.0, 125.0)]),
        ("c3", [("t1", 25.0, 56.0), ("t2", 55.0, 118.0)]),
        ("c4", [("t1", 35.0, 76.0)]),
    ]
    cases = [_mk(cid, tiers) for cid, tiers in specs]
    budget = 100.0
    max_k = 2
    res = allocate_portfolio({"cases": cases, "budget_currency": budget, "max_projects": max_k})

    # Independent brute-force verification across all combinations.
    choices_per_case = [
        [(0.0, 0.0)] + [(cap, gross - cap) for _, cap, gross in tiers] for _, tiers in specs
    ]
    best_bf = 0.0
    for combo in itertools.product(*choices_per_case):
        used_k = sum(1 for cap, net in combo if net > 0)
        tot_c = sum(cap for cap, _ in combo)
        tot_v = sum(net for _, net in combo)
        if used_k <= max_k and tot_c <= budget + 1e-9:
            best_bf = max(best_bf, tot_v)
    assert math.isclose(
        res["portfolio_optimum"]["optimal_incremental_net_currency"], best_bf, rel_tol=1e-9
    )

    # Multi-period phased allocation: financial NPV discounted, real totals NEVER discounted!
    phased = allocate_portfolio(
        {
            "cases": cases,
            "discount_rate": 0.1,
            "periods": [
                {"id": "Y1", "budget_currency": 60.0, "max_projects": 1, "rollover_unused": True},
                {"id": "Y2", "budget_currency": 60.0, "max_projects": 2},
            ],
        }
    )
    assert phased["period_count"] == 2
    assert (
        phased["totals"]["discounted_expected_net_currency"]
        < phased["totals"]["expected_net_currency"]
    )
    assert phased["totals"]["real_consequences_discounted"] is False
    assert phased["two_ledger_totals"]["real_consequences_discounted"] is False


def test_audit_capture_gap_intervals_blockers_and_attribution_closure():
    # Conservative interval subtraction + overissued closure from flagship example.
    res = audit_capture_gap(get_example("capture-gap")["payload"])
    cg = res["capture_gap"]
    assert cg["comparable"] is True
    assert cg["status"] == "under_captured"
    assert cg["gap_interval"] == {"low": -340_000.0, "high": -190_000.0}
    ac = res["attribution_closure"]
    assert ac["status"] == "overissued"

    # Attribution closure boundary cases: within_consequence & possible_overissuance.
    within = audit_capture_gap(
        {
            "consequence": {
                "amount": {"low": 100.0, "high": 120.0},
                "unit": "tCO2e",
                "period": "2026",
                "fidelity": "F2",
            },
            "claims": [
                {"id": "a", "amount": 40.0, "unit": "tCO2e", "period": "2026", "fidelity": "F2"},
                {"id": "b", "amount": 60.0, "unit": "tCO2e", "period": "2026", "fidelity": "F2"},
            ],
        }
    )
    assert within["attribution_closure"]["status"] == "within_consequence"

    possible = audit_capture_gap(
        {
            "consequence": {
                "amount": {"low": 100.0, "high": 120.0},
                "unit": "tCO2e",
                "period": "2026",
                "fidelity": "F2",
            },
            "claims": [
                {
                    "id": "a",
                    "amount": {"low": 95.0, "high": 115.0},
                    "unit": "tCO2e",
                    "period": "2026",
                    "fidelity": "F2",
                }
            ],
        }
    )
    assert possible["attribution_closure"]["status"] == "possible_overissuance"

    # Comparability blockers (unit, period, basis, F0, exclusivity) block gap calculation.
    blocked = audit_capture_gap(
        {
            "capture": {
                "amount": 100.0,
                "unit": "USD",
                "period": "2025",
                "basis": "nominal",
                "fidelity": "F0",
                "exclusivity": "non_exclusive",
            },
            "attributed_value": {
                "amount": 200.0,
                "unit": "EUR",
                "period": "2026",
                "basis": "real_2026",
                "fidelity": "F2",
            },
        }
    )
    assert blocked["capture_gap"]["comparable"] is False
    assert blocked["capture_gap"]["status"] == "blocked_incomparable"
    assert blocked["capture_gap"]["gap_interval"] is None
    assert len(blocked["capture_gap"]["gap_blockers"]) >= 5
