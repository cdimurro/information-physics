"""Tests for information-physics 0.3.0 upgrades (phased MCKP, priors, break-even)."""

from __future__ import annotations

import json

import pytest

import information_physics as ip
from information_physics import (
    DecisionOption,
    allocate_decision_portfolio_from_dict,
    allocate_phased_decision_portfolio,
    compute_decision_break_even,
    compute_measurement_break_even,
    discretize_continuous_prior,
    evaluate_decision_policy,
    evaluate_decision_policy_from_dict,
    sensor_channel,
)
from information_physics.mcp_server import TOOLS, handle_request


def test_version_and_exact_10_mcp_tools() -> None:
    assert ip.__version__ == "0.3.0"
    assert len(TOOLS) == 10


@pytest.mark.parametrize(
    "dist,params",
    [
        ("uniform", {"low": 100.0, "high": 200.0}),
        ("triangular", {"low": 100.0, "mode": 140.0, "high": 220.0}),
        ("normal", {"mean": 150.0, "std": 20.0}),
        ("lognormal", {"mean": 150.0, "std": 30.0}),
    ],
)
def test_discretize_continuous_prior_quantiles_and_guardrails(dist: str, params: dict) -> None:
    worlds = discretize_continuous_prior(
        dist,
        n_quantiles=5,
        protected_max=180.0,
        exergy_destroyed_slope=2.0,
        **params,
    )
    assert len(worlds) == 5
    vals = [w.value for w in worlds]
    assert vals == sorted(vals)
    assert pytest.approx(sum(w.probability for w in worlds), abs=1e-9) == 1.0
    for w in worlds:
        assert w.protected_requirement_met is (w.value <= 180.0)
        assert w.exergy_destroyed_mwh == pytest.approx(2.0 * w.value, rel=1e-5)


def test_continuous_prior_via_mcp_evaluate_and_price_measurement() -> None:
    resp = handle_request(
        "tools/call",
        {
            "name": "evaluate_decision_policy",
            "arguments": {
                "case_id": "steam-header-prior",
                "title": "Steam header retrofit under continuous temperature prior",
                "continuous_prior": {
                    "distribution": "normal",
                    "mean": 160.0,
                    "std": 25.0,
                    "n_quantiles": 5,
                    "unit_label": "C",
                },
                "options": [
                    {
                        "id": "keep",
                        "label": "Keep existing",
                        "upfront_cost_currency": 0.0,
                        "is_safe_fallback": True,
                        "financial_payoff_by_world": {},
                    },
                    {
                        "id": "retrofit_hp",
                        "label": "Install HTHP",
                        "upfront_cost_currency": 120000.0,
                        "payoff_slope": 1200.0,
                        "payoff_intercept": 10000.0,
                        "exergy_avoided_slope": 3.0,
                    },
                ],
                "checks": [{"id": "thermowell_audit", "accuracy": 0.95, "cost": 5000.0}],
            },
        },
    )
    sc = json.loads(resp["content"][0]["text"])
    assert sc["verdict"] in ("act_now", "check_first")
    assert "break_even_sensitivity" in sc
    be = sc["break_even_sensitivity"]
    assert be["act_now_capex_headroom_currency"] > 0.0
    assert be["evpi_max_check_budget_currency"] >= 0.0

    resp2 = handle_request(
        "tools/call",
        {
            "name": "price_measurement",
            "arguments": {
                "case_id": "pipe-loss-prior",
                "title": "Unmetered header exergy loss",
                "continuous_prior": {
                    "distribution": "triangular",
                    "low": 50.0,
                    "mode": 120.0,
                    "high": 300.0,
                    "n_quantiles": 5,
                    "exergy_destroyed_slope": 1.0,
                },
                "exergy_price_per_mwh_ex": 80.0,
                "candidate_measurements": [{"id": "clamp_meter", "accuracy": 0.92, "cost": 2500.0}],
            },
        },
    )
    sc2 = json.loads(resp2["content"][0]["text"])
    assert "break_even_sensitivity" in sc2
    row = sc2["break_even_sensitivity"]["candidate_break_evens"][0]
    assert row["channel_id"] == "clamp_meter"
    assert row["break_even_exergy_price_per_mwh_ex"] > 0.0


def test_phased_multi_period_mckp_preserves_guardrail_quarantine() -> None:
    def _make_proj(cid: str, cost: float, payoff: float, blocked: bool = False) -> dict:
        return {
            "case_id": cid,
            "title": f"Project {cid}",
            "case_guardrails": {"safety_permit": False if blocked else True},
            "worlds": [
                {"id": "low", "probability": 0.5},
                {"id": "high", "probability": 0.5},
            ],
            "options": (
                []
                if blocked
                else [
                    {
                        "id": "baseline",
                        "label": "No action",
                        "upfront_cost_currency": 0.0,
                        "is_safe_fallback": True,
                        "financial_payoff_by_world": {"low": 0.0, "high": 0.0},
                    }
                ]
            )
            + [
                {
                    "id": "invest",
                    "label": "Invest",
                    "upfront_cost_currency": cost,
                    "financial_payoff_by_world": {"low": payoff * 0.8, "high": payoff * 1.2},
                    "exergy_avoided_by_world": {"low": 100.0, "high": 200.0},
                },
            ],
        }

    payload = {
        "discount_rate": 0.10,
        "periods": [
            {"id": "Year1", "budget_currency": 120000.0, "rollover_unused": True},
            {"id": "Year2", "budget_currency": 120000.0},
        ],
        "projects": [
            _make_proj("p_high_roi", 100000.0, 260000.0),
            _make_proj("p_second", 110000.0, 220000.0),
            _make_proj("p_blocked", 50000.0, 900000.0, blocked=True),
        ],
    }

    resp = handle_request(
        "tools/call",
        {"name": "allocate_decision_portfolio", "arguments": payload},
    )
    sc = json.loads(resp["content"][0]["text"])
    assert sc["period_count"] == 2
    funded_ids = [d["case_id"] for d in sc["funded_decisions"]]
    assert "p_high_roi" in funded_ids
    assert "p_second" in funded_ids
    assert "p_blocked" not in funded_ids
    quarantined_ids = [q["case_id"] for q in sc["quarantined_guardrail_blocked"]]
    assert "p_blocked" in quarantined_ids
    assert sc["totals"]["discounted_expected_net_currency"] < sc["totals"]["expected_net_currency"]

    res_direct = allocate_decision_portfolio_from_dict(payload)
    assert res_direct["period_allocations"][0]["period_id"] == "Year1"
    assert res_direct["period_allocations"][1]["period_id"] == "Year2"
    assert len(res_direct["funded_decisions"]) == 2

    p_objs = [evaluate_decision_policy_from_dict(item) for item in payload["projects"]]
    phased = allocate_phased_decision_portfolio(p_objs, payload["periods"], discount_rate=0.08)
    assert phased["period_count"] == 2


def test_break_even_helpers_direct() -> None:
    worlds = discretize_continuous_prior("uniform", low=10.0, high=50.0, n_quantiles=4)
    opts = [
        DecisionOption(
            id="act",
            label="Act",
            upfront_cost_currency=20000.0,
            financial_payoff_by_world={w.id: 1000.0 * w.value for w in worlds},
            exergy_avoided_by_world={w.id: 5.0 * w.value for w in worlds},
        )
    ]
    chk = sensor_channel("audit", worlds, accuracy=0.9, cost=1500.0)
    pol = evaluate_decision_policy(
        case_id="be-test", title="BE test", worlds=worlds, options=opts, checks=[chk]
    )
    be = compute_decision_break_even(pol.to_dict())
    assert be["act_now_capex_headroom_currency"] == pytest.approx(10000.0, rel=1e-4)

    m_be = compute_measurement_break_even(
        {
            "exergy_price_per_mwh_ex": 100.0,
            "ranked_measurements": [
                {
                    "channel_id": "s1",
                    "incremental_evsi_mwh_ex": 50.0,
                    "measurement_cost_currency": 2000.0,
                    "gross_savings_currency": 5000.0,
                }
            ],
        }
    )
    assert m_be["candidate_break_evens"][0]["break_even_exergy_price_per_mwh_ex"] == pytest.approx(
        40.0
    )
