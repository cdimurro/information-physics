"""Regression tests for the public decision tools' non-compensatory safety gates."""

import json

import pytest

from information_physics.mcp_server import JsonRpcError, McpSession, handle_request


def call(name, arguments):
    response = handle_request("tools/call", {"name": name, "arguments": arguments})
    return json.loads(response["content"][0]["text"])


def case(*, local=None, protection=False, hazard_probability=0.5):
    choice = {
        "id": "retrofit",
        "upfront_cost_currency": 10,
        "financial_payoff_by_world": {"verified": 110, "hazard": 10010},
    }
    if local is not None:
        choice["guardrails_by_world"] = local
    return {
        "case_id": "protected-retrofit",
        "worlds": [
            {"id": "verified", "probability": 1 - hazard_probability},
            {
                "id": "hazard",
                "probability": hazard_probability,
                "protected_requirement_met": protection,
            },
        ],
        "options": [
            choice,
            {"id": "wait", "is_safe_fallback": True, "financial_payoff_by_world": {}},
        ],
    }


@pytest.mark.parametrize(
    "local",
    [
        None,
        {},
        {"hazard": {}},
        {"hazard": {"noise_limit": True}},
        {"hazard": {"protected_requirement_met": True}},
        {"hazard": {"noise_limit": True, "permit": False}},
        {"hazard": {"noise_limit": True, "permit": None}},
    ],
)
@pytest.mark.parametrize("protection", [False, None])
def test_world_failure_survives_option_evidence(local, protection):
    scenario = case(local=local, protection=protection)
    policy = call("evaluate_decision_policy", scenario)
    assert policy["verdict"] == "do_not_act"
    assert policy["recommended_option_id"] == "wait"
    reasons = policy["disqualified_options"][0]["reasons"]
    assert any("hazard" in reason and "protected requirement" in reason for reason in reasons)
    if local and "permit" in local["hazard"]:
        assert any("permit" in reason for reason in reasons)

    scenario["checks"] = [
        {
            "id": "inspection",
            "cost": 2,
            "matrix": {"verified": {"clear": 0.5, "mixed": 0.5}, "hazard": {"mixed": 1.0}},
        }
    ]
    policy = call("evaluate_decision_policy", scenario)
    assert policy["verdict"] == "check_first"
    assert {s["signal"]: s["recommended_option_id"] for s in policy["recommended_playbook"]} == {
        "clear": "retrofit",
        "mixed": "wait",
    }
    assert policy["expected_net_currency"] == pytest.approx(23)
    for basis, capital in [("expected", 4.5), ("worst_case_peak", 12)]:
        plan = call(
            "allocate_decision_portfolio",
            {"projects": [scenario], "budget_currency": 100, "capital_basis": basis},
        )
        (funded,) = plan["funded_decisions"]
        assert funded["mode"] == "check_first"
        assert plan["capital_allocated_currency"] == pytest.approx(capital)
        assert plan["totals"]["expected_net_currency"] == pytest.approx(23)


@pytest.mark.parametrize("value", [False, None])
def test_case_and_option_vetoes_are_independent(value):
    scenario = case(local={"hazard": {"permit": True}}, protection=True)
    scenario["case_guardrails"] = {"permit": value}
    scenario["options"][0]["guardrails"] = {"clearance": value}
    policy = call("evaluate_decision_policy", scenario)
    assert policy["verdict"] == "do_not_act"
    reasons = policy["disqualified_options"][0]["reasons"]
    assert any("case guardrail" in reason and "permit" in reason for reason in reasons)
    assert any("option guardrail" in reason and "clearance" in reason for reason in reasons)


def test_rare_supported_hazard_is_not_treated_as_impossible():
    scenario = case(hazard_probability=1e-14)
    assert call("evaluate_decision_policy", scenario)["verdict"] == "do_not_act"
    scenario["checks"] = [{"id": "perfect", "accuracy": 1}]
    policy = call("evaluate_decision_policy", scenario)
    assert policy["verdict"] == "check_first"
    assert {s["recommended_option_id"] for s in policy["recommended_playbook"]} == {
        "wait",
        "retrofit",
    }


@pytest.mark.parametrize("protection", ["false", 1])
def test_malformed_world_protection_is_not_coerced_to_pass(protection):
    with pytest.raises(JsonRpcError, match="protected_requirement_met must be boolean or null"):
        call("evaluate_decision_policy", case(protection=protection))


def test_fallback_label_does_not_waive_intervention_requirements():
    scenario = case()
    scenario["options"][0]["is_safe_fallback"] = True
    assert call("evaluate_decision_policy", scenario)["verdict"] == "do_not_act"


def test_composed_checks_allow_a_verified_action():
    scenario = case(local={"hazard": {"limit": True}}, protection=True)
    scenario["case_guardrails"] = {"permit": True}
    scenario["options"][0]["guardrails"] = {"clearance": True}
    assert call("evaluate_decision_policy", scenario)["recommended_option_id"] == "retrofit"


@pytest.mark.parametrize("protocol", ["2024-11-05", "2025-11-25"])
def test_decision_tools_advertise_unresolved_approval(protocol):
    session = McpSession()
    negotiated = session("initialize", {"protocolVersion": protocol})
    assert negotiated["protocolVersion"] == protocol
    direct, portfolio, *_ = session("tools/list", {})["tools"]
    for tool, schema in [
        (direct, direct["inputSchema"]),
        (portfolio, portfolio["inputSchema"]["properties"]["projects"]["items"]),
    ]:
        assert "screening, not clearance" in tool["description"]
        guards = schema["properties"]["case_guardrails"]
        assert "null for unresolved" in guards["description"]
        assert guards["additionalProperties"]["type"] == ["boolean", "null"]


@pytest.mark.parametrize("approval", [None, False])
def test_imperfect_inspection_and_noise_do_not_clear_relief(approval):
    scenario = case(protection=True)
    scenario["case_guardrails"] = {"relief_approval": approval, "noise": True}
    scenario["checks"] = [
        {
            "id": "inspection",
            "cost": 2200,
            "matrix": {
                "verified": {"positive": 0.82, "negative": 0.18},
                "hazard": {"positive": 0.30, "negative": 0.70},
            },
        }
    ]
    policy = call("evaluate_decision_policy", scenario)
    assert policy["verdict"] == "do_not_act"
    assert policy["recommended_option_id"] == "wait"
    assert policy["recommended_check_id"] is None
    assert {x["recommended_option_id"] for x in policy["recommended_playbook"]} == {"wait"}
    assert any(
        "relief_approval" in reason for reason in policy["disqualified_options"][0]["reasons"]
    )
