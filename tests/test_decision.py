"""Tests for Tool 2 (evaluate_case): verdicts, limits, intervals, follow-ups, robustness."""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from information_physics import (
    EvidenceContradictionError,
    ValidationError,
    evaluate_case,
    get_example,
)


def _two_world_case(
    *, case_limits=None, limit_policies=None, cand_channels=None, capture_good=200.0
):
    return {
        "id": "case-test",
        "title": "Test Decision Case",
        "currency": "USD",
        "horizon": "1y",
        "decision_party": "owner",
        "case_limits": case_limits or {},
        "limit_policies": limit_policies or {},
        "worlds": [
            {"id": "bad", "probability": 0.4},
            {"id": "good", "probability": 0.6},
        ],
        "current_channel": {"id": "blind", "kind": "current", "observes": {"mode": "blind"}},
        "candidate_channels": cand_channels or [],
        "actions": [
            {
                "id": "wait",
                "is_baseline": True,
                "capital": 0.0,
                "outcomes_by_world": {"bad": [], "good": []},
            },
            {
                "id": "invest",
                "capital": 100.0,
                "outcomes_by_world": {
                    "bad": [
                        {
                            "party": "owner",
                            "kind": "change",
                            "capture": {"amount": 40.0, "currency": "USD", "mechanism": "cashflow"},
                            "limits": {"safety": "breach"},
                        }
                    ],
                    "good": [
                        {
                            "party": "owner",
                            "kind": "change",
                            "capture": {
                                "amount": capture_good,
                                "currency": "USD",
                                "mechanism": "cashflow",
                            },
                            "limits": {"safety": "pass"},
                        }
                    ],
                },
            },
        ],
    }


def test_zero_tolerance_blocks_noisy_channel_while_explicit_tolerance_prints_verbatim():
    noisy = {
        "id": "noisy_test",
        "kind": "candidate",
        "cost": {"amount": 5.0, "currency": "USD"},
        "observes": {"mode": "accuracy", "value": 0.95},
    }
    # Default max_breach_probability=0.0: noisy 95% sensor cannot zero out 'bad'.
    strict = evaluate_case(_two_world_case(cand_channels=[noisy]))
    assert strict["verdict"] == "do_not_commit"

    # Exact rational P(bad | signal='good') = (0.4*0.05)/(0.4*0.05 + 0.6*0.95) = 2/59.
    exact_p_bad_given_good = float(
        Fraction(4, 10)
        * Fraction(5, 100)
        / (Fraction(4, 10) * Fraction(5, 100) + Fraction(6, 10) * Fraction(95, 100))
    )
    tol_case = _two_world_case(
        cand_channels=[noisy],
        limit_policies={"safety": {"max_breach_probability": 0.05}},
    )
    res = evaluate_case(tol_case)
    assert res["verdict"] == "upgrade_channel"
    assert res["recommended_channel_id"] == "noisy_test"
    disp = res["decision_record"]["display"]
    assert 'Declared breach tolerance "safety": max=0.05' in disp
    assert "computed posterior_breach_prob=" in disp
    actual_p = res["recommendation"]["breach_report"]["safety"]["posterior_breach_probability"]
    assert math.isclose(actual_p, exact_p_bad_given_good, rel_tol=1e-9)


def test_unrelated_channel_never_clears_case_limit_while_opt_in_resolves_case_limits_does():
    perfect_world_only = {
        "id": "world_sensor",
        "kind": "candidate",
        "cost": {"amount": 5.0, "currency": "USD"},
        "observes": {"mode": "partition", "groups": {"b": ["bad"], "g": ["good"]}},
    }
    # Case limit 'permit' is unverified -> world_sensor cannot clear it!
    c = _two_world_case(case_limits={"permit": "unverified"}, cand_channels=[perfect_world_only])
    res = evaluate_case(c)
    assert res["verdict"] == "do_not_commit"
    single = {r["limit"]: r for r in res["robustness"]["value_if_passed"]["single_limit"]}
    assert single["permit"]["delta_expected_net_currency"] > 0.0

    # Opt-in channel explicitly declaring resolves_case_limits clears permit on pass branch.
    permit_and_sensor = {
        **perfect_world_only,
        "id": "sensor_plus_permit_check",
        "resolves_case_limits": {
            "permit": {
                "pass_probability": 0.8,
                "pass_signal": "permit_ok",
                "breach_signal": "permit_denied",
            }
        },
    }
    c2 = _two_world_case(case_limits={"permit": "unverified"}, cand_channels=[permit_and_sensor])
    res2 = evaluate_case(c2)
    assert res2["verdict"] == "upgrade_channel"
    assert res2["recommended_channel_id"] == "sensor_plus_permit_check"
    # Exact expected net: P(good & permit_ok)*(200-100) - cost = (0.6 * 0.8)*100 - 5 = 43.0
    assert math.isclose(res2["recommendation"]["expected_net_low"], 43.0, rel_tol=1e-12)


_PERMIT_CHECK = {
    "id": "permit_check",
    "kind": "candidate",
    "cost": {"amount": 5.0, "currency": "USD"},
    "observes": {"mode": "partition", "groups": {"b": ["bad"], "g": ["good"]}},
    "resolves_case_limits": {"permit": {"pass_probability": 0.8}},
}


@pytest.mark.parametrize(
    "recorded",
    [
        {"case_limits": {"permit": "breach"}},
        {
            "case_limits": {"permit": "unverified"},
            "limit_verifications": [{"limit": "permit", "status": "breach"}],
        },
    ],
)
def test_check_cannot_clear_a_recorded_breach(recorded):
    case = {**_two_world_case(cand_channels=[_PERMIT_CHECK]), **recorded}
    res = evaluate_case(case)
    assert res["verdict"] == "do_not_commit"
    assert res["recommended_channel_id"] is None


def test_check_does_not_reopen_a_recorded_pass():
    res = evaluate_case(
        _two_world_case(case_limits={"permit": "pass"}, cand_channels=[_PERMIT_CHECK])
    )
    assert res["recommended_channel_id"] == "permit_check"
    # The pass stands, so only the world signal matters: 0.6 * (200 - 100) - 5 = 55.
    assert math.isclose(res["recommendation"]["expected_net_low"], 55.0, rel_tol=1e-12)


def test_check_must_name_a_declared_case_limit():
    with pytest.raises(ValidationError, match="declare each one there as 'unverified'"):
        evaluate_case(_two_world_case(cand_channels=[_PERMIT_CHECK]))


def test_observations_limit_verifications_and_contradiction_error():
    uw = get_example("underwriting")["payload"]
    r0 = evaluate_case(uw)
    assert r0["verdict"] == "upgrade_channel"

    # After observing audit_clear, posterior puts 1.0 on sound_collateral -> commit_now!
    r1 = evaluate_case(
        {
            **uw,
            "observations": [
                {"channel_id": "independent_engineering_audit", "signal": "audit_clear"}
            ],
        }
    )
    assert r1["verdict"] == "commit_now"
    assert r1["recommended_action_id"] == "fund_senior_loan"
    assert math.isclose(r1["recommendation"]["expected_net_low"], 240_000.0)

    # Recording a case limit breach blocks non-baseline commitment even after audit_clear!
    r2 = evaluate_case(
        {
            **uw,
            "observations": [
                {"channel_id": "independent_engineering_audit", "signal": "audit_clear"}
            ],
            "limit_verifications": [
                {"limit": "environmental_clearance", "status": "breach", "evidence": "epa_notice"}
            ],
        }
    )
    assert r2["verdict"] == "do_not_commit"

    # Contradictory sequential observations raise EvidenceContradictionError.
    with pytest.raises(EvidenceContradictionError):
        evaluate_case(
            {
                **uw,
                "observations": [
                    {"channel_id": "independent_engineering_audit", "signal": "audit_clear"},
                    {"channel_id": "independent_engineering_audit", "signal": "audit_red_flag"},
                ],
            }
        )


def test_interval_dominance_invariant_vs_indeterminate_and_blocked_without_baseline():
    # Overlapping interval bounds -> indeterminate_interval!
    indet_case = {
        "id": "iv-case",
        "decision_party": "owner",
        "worlds": [{"id": "w", "probability": 1.0}],
        "actions": [
            {"id": "wait", "is_baseline": True, "capital": 0.0, "outcomes_by_world": {"w": []}},
            {
                "id": "proj",
                "capital": 100.0,
                "outcomes_by_world": {
                    "w": [
                        {
                            "party": "owner",
                            "kind": "change",
                            "capture": {"amount": {"low": 80.0, "high": 150.0}, "currency": "USD"},
                        }
                    ]
                },
            },
        ],
    }
    res_indet = evaluate_case(indet_case)
    assert res_indet["verdict"] == "indeterminate_interval"
    assert res_indet["interval_status"] == "indeterminate"

    # Strictly dominant interval -> commit_now with interval_status == 'invariant'
    inv_case = {
        **indet_case,
        "actions": [
            indet_case["actions"][0],
            {
                "id": "proj",
                "capital": 100.0,
                "outcomes_by_world": {
                    "w": [
                        {
                            "party": "owner",
                            "kind": "change",
                            "capture": {"amount": {"low": 120.0, "high": 160.0}, "currency": "USD"},
                        }
                    ]
                },
            },
        ],
    }
    res_inv = evaluate_case(inv_case)
    assert res_inv["verdict"] == "commit_now"
    assert res_inv["interval_status"] == "invariant"

    # No baseline and case limit breached -> blocked_by_limit
    blocked = {
        "id": "blk",
        "decision_party": "owner",
        "case_limits": {"permit": "breach"},
        "worlds": [{"id": "w", "probability": 1.0}],
        "actions": [
            {
                "id": "build",
                "capital": 50.0,
                "outcomes_by_world": {
                    "w": [
                        {
                            "party": "owner",
                            "kind": "change",
                            "capture": {"amount": 200.0, "currency": "USD"},
                        }
                    ]
                },
            }
        ],
    }
    assert evaluate_case(blocked)["verdict"] == "blocked_by_limit"


def test_joint_value_if_passed_with_two_unverified_limits():
    c = _two_world_case(
        case_limits={"permit_a": "unverified", "permit_b": "unverified"},
        cand_channels=[
            {
                "id": "perfect",
                "kind": "candidate",
                "cost": {"amount": 5.0, "currency": "USD"},
                "observes": {"mode": "partition", "groups": {"b": ["bad"], "g": ["good"]}},
            }
        ],
    )
    res = evaluate_case(c)
    vip = res["robustness"]["value_if_passed"]
    # Passing either permit alone unlocks 0; passing both jointly unlocks +55!
    single = {r["limit"]: r for r in vip["single_limit"]}
    assert single["permit_a"]["delta_expected_net_currency"] == 0.0
    assert single["permit_b"]["delta_expected_net_currency"] == 0.0
    assert math.isclose(vip["all_unverified_passed"]["delta_expected_net_currency"], 55.0)
