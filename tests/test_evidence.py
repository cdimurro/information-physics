"""Tests for Tool 1 (audit_evidence): blindness pairs, DPI, claim identification, and RBI B*."""

from __future__ import annotations

import math

from information_physics import audit_evidence


def test_audit_evidence_separates_completely_hidden_and_insufficiently_separated_pairs():
    # World pair (w1, w2) has TV == 0 under partial_channel -> completely_hidden_pairs.
    # Under noisy_channel (accuracy=0.8), TV=0.6>0 yet breach prob > 0 -> insufficiently separated.
    base_worlds = [
        {"id": "bad", "probability": 0.5, "facts": {"score": 0.2}},
        {"id": "good", "probability": 0.5, "facts": {"score": 0.9}},
    ]
    res_blind = audit_evidence(
        {
            "worlds": base_worlds,
            "current_channel": {"id": "blind_ch", "kind": "current", "observes": {"mode": "blind"}},
            "claim": {
                "value_by_world": {"bad": 0.2, "good": 0.9},
                "threshold": 0.5,
                "relation": "at_least",
            },
        }
    )
    assert len(res_blind["completely_hidden_pairs"]) == 1
    assert res_blind["claim_audit"]["status"] == "unidentified"

    res_noisy = audit_evidence(
        {
            "worlds": base_worlds,
            "current_channel": {
                "id": "noisy_ch",
                "kind": "current",
                "observes": {"mode": "accuracy", "value": 0.8},
            },
            "claim": {
                "value_by_world": {"bad": 0.2, "good": 0.9},
                "threshold": 0.5,
                "relation": "at_least",
            },
            "world_breach_flags": {"bad": True, "good": False},
            "max_breach_probability": 0.05,
        }
    )
    assert res_noisy["completely_hidden_pairs"] == []
    assert len(res_noisy["insufficiently_separated_pairs"]) == 1


def test_audit_evidence_dpi_and_rbi_compute_ladder():
    res = audit_evidence(
        {
            "worlds": [
                {"id": "fail", "probability": 0.4, "facts": {"yield": 0.7}},
                {"id": "pass", "probability": 0.6, "facts": {"yield": 1.4}},
            ],
            "current_channel": {"id": "c0", "kind": "current", "observes": {"mode": "blind"}},
            "candidate_channels": [
                {
                    "id": "rung_1",
                    "kind": "compute_rung",
                    "budget_units": 10,
                    "cost": {
                        "amount": 100,
                        "currency": "USD",
                        "resources": [{"metric": "gpu_hours", "amount": 2, "unit": "h"}],
                    },
                    "observes": {"mode": "accuracy", "value": 0.75},
                },
                {
                    "id": "rung_2",
                    "kind": "compute_rung",
                    "budget_units": 50,
                    "cost": {"amount": 400, "currency": "USD"},
                    "observes": {"mode": "partition", "groups": {"f": ["fail"], "p": ["pass"]}},
                },
            ],
            "compare_distributions": {
                "p": {"fail": 0.9, "pass": 0.1},
                "q": {"fail": 0.2, "pass": 0.8},
            },
            "claim": {
                "value_by_world": {"fail": 0.7, "pass": 1.4},
                "threshold": 1.0,
                "relation": "at_least",
            },
            "authorized_budget_units": 50,
        }
    )
    assert res["dpi_audit"]["full_kl_bits"] > 0.0
    assert math.isclose(res["dpi_audit"]["visible_kl_bits"], 0.0, abs_tol=1e-12)
    rbi = res["rbi_audit"]
    assert rbi is not None
    assert rbi["minimum_identifying_budget_b_star"] == 50
    assert rbi["admissible_under_budget"] is True
    assert rbi["monotone_evsi_verified"] is True
