"""Tests for the closed-loop multi-action Decision Policy & Capital Allocation Engine."""

from __future__ import annotations

import json
import math

import pytest

from information_physics import (
    DecisionError,
    DecisionOption,
    WorldState,
    allocate_decision_portfolio,
    allocate_decision_portfolio_from_dict,
    evaluate_decision_policy,
    evaluate_decision_policy_from_dict,
    get_schema,
    sensor_channel,
    starter_template,
)
from information_physics.cli import main
from information_physics.mcp_server import handle_request


def test_check_first_unlocks_guardrail_blocked_option_and_emits_contingency_playbook():
    res = evaluate_decision_policy_from_dict(starter_template("policy"))
    assert res.verdict == "check_first"
    assert res.recommended_check_id == "header_thermocouple_audit"
    assert res.recommended_option_id is None

    # Blind right now: install_heat_pump is DISQUALIFIED because steam_340C breaches
    # compressor_discharge_limit, so acting blind must pick install_economizer!
    assert res.blind_decision["recommended_option_id"] == "install_economizer"
    assert [d["option_id"] for d in res.disqualified_options] == ["install_heat_pump"]

    # After $2,200 thermocouple audit, playbook switches action by signal:
    # steam_180C -> install_heat_pump (net +$170,000, safely unlocked!)
    # steam_260C -> install_economizer (net +$75,000)
    # steam_340C -> install_economizer (net +$70,000, avoiding compressor breach!)
    by_sig = {step["signal"]: step["recommended_option_id"] for step in res.recommended_playbook}
    assert by_sig == {
        "steam_180C": "install_heat_pump",
        "steam_260C": "install_economizer",
        "steam_340C": "install_economizer",
    }
    expected_gross = 0.45 * 170_000.0 + 0.35 * 75_000.0 + 0.20 * 70_000.0
    assert math.isclose(res.expected_net_currency, expected_gross - 2_200.0, rel_tol=1e-9)
    assert res.check_evaluations[0]["unlocks_previously_blocked_option"] is True
    assert res.check_evaluations[0]["changes_decision"] is True
    assert res.accounts[1].admissible is True


def test_act_now_when_check_does_not_change_decision_and_externalities_stay_separate():
    worlds = [
        WorldState("w1", "high demand", 0.0, 0.6, True),
        WorldState("w2", "low demand", 0.0, 0.4, True),
    ]
    options = [
        DecisionOption(
            id="walk_away",
            label="Walk away",
            upfront_cost_currency=0.0,
            is_safe_fallback=True,
            financial_payoff_by_world={"w1": 0.0, "w2": 0.0},
        ),
        DecisionOption(
            id="upgrade_controls",
            label="Upgrade controls",
            upfront_cost_currency=20_000.0,
            financial_payoff_by_world={"w1": 90_000.0, "w2": 50_000.0},
            exergy_avoided_by_world={"w1": 100.0, "w2": 60.0},
            externalities_by_world={
                "w1": {"grid_operator": {"exergy_capacity_mwh_ex": 30.0}},
                "w2": {"grid_operator": {"exergy_capacity_mwh_ex": 10.0}},
            },
        ),
    ]
    # Upgrade controls dominates walk_away in BOTH worlds -> EVPI == 0 -> check is worthless!
    audit = sensor_channel("expensive_study", worlds, accuracy=1.0, cost=5_000.0)
    res = evaluate_decision_policy(
        case_id="controls-now",
        title="Controls upgrade",
        worlds=worlds,
        options=options,
        checks=[audit],
    )
    assert res.verdict == "act_now"
    assert res.recommended_option_id == "upgrade_controls"
    assert math.isclose(res.perfect_information["evpi_currency"], 0.0, abs_tol=1e-9)
    assert res.check_evaluations[0]["changes_decision"] is False
    assert res.check_evaluations[0]["net_gain_over_act_now_currency"] < 0.0
    # Unpriced grid externality is recorded in its own separate account without shadow prices
    ext_accs = [a for a in res.accounts if a.account_type == "mechanism_impact"]
    assert len(ext_accs) == 1
    assert ext_accs[0].affected_party == "grid_operator"
    assert math.isclose(ext_accs[0].dimension("exergy_capacity_mwh_ex"), 22.0, rel_tol=1e-9)
    assert ext_accs[0].dimension("financial_cash_flow") == 0.0


def test_do_not_act_and_blocked_by_guardrail_verdicts():
    worlds = [WorldState("only", "only world", 0.0, 1.0, True)]
    res_no = evaluate_decision_policy(
        case_id="neg-npv",
        title="Unprofitable project",
        worlds=worlds,
        options=[
            DecisionOption("keep", "Keep", 0.0, {"only": 0.0}, is_safe_fallback=True),
            DecisionOption("bad", "Bad capex", 100_000.0, {"only": 60_000.0}),
        ],
    )
    assert res_no.verdict == "do_not_act"
    assert res_no.recommended_option_id == "keep"

    res_blk = evaluate_decision_policy(
        case_id="breach-only",
        title="Unpermitted capex",
        worlds=worlds,
        options=[DecisionOption("risky", "Risky", 10_000.0, {"only": 500_000.0})],
        case_guardrails={"air_permit_approved": False},
    )
    assert res_blk.verdict == "blocked_by_guardrail"
    assert res_blk.accounts[-1].admissible is False


def test_allocate_decision_portfolio_mixes_act_now_and_check_first_with_exact_mckp():
    with open("examples/facility_capital_allocation.json", "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    plan = allocate_decision_portfolio_from_dict(payload)
    assert plan["portfolio_optimum"]["certified_optimal"] is True
    # Must quarantine the unpermitted flare expander despite its $300k net payoff!
    assert [q["case_id"] for q in plan["quarantined_guardrail_blocked"]] == [
        "unpermitted-flare-turbine"
    ]
    # Under $240k budget: exact MCKP funds all 3 admissible projects by choosing
    # check_first on boiler (~$105k expected), smart_bypass_valves ($75k, not $175k full chiller!),
    # and waste_heat_preheater ($60k) -> total ~$240k, beating greedy top-1!
    assert len(plan["funded_decisions"]) == 3
    modes = {
        f["case_id"]: (f["mode"], f["option_id"] or f["check_id"]) for f in plan["funded_decisions"]
    }
    assert modes["boiler-retrofit"] == ("check_first", "header_thermocouple_audit")
    assert modes["cooling-loop-upgrade"] == ("act_now", "smart_bypass_valves")
    assert modes["scrap-preheater"] == ("act_now", "waste_heat_preheater")
    assert plan["value_of_computation"]["voc_currency"] > 0.0

    # Worst-case peak basis enforces conservative peak capital <= budget
    peak_plan = allocate_decision_portfolio_from_dict(
        {**payload, "capital_basis": "worst_case_peak"}
    )
    assert peak_plan["capital_allocated_currency"] <= 250_000.0 + 1e-9
    assert peak_plan["portfolio_optimum"]["certified_optimal"] is True


def test_policy_and_allocate_cli_mcp_schema_and_validation(tmp_path, capsys):
    assert "options" in get_schema("policy")["required"]
    assert "projects" in get_schema("allocate")["required"]

    pol_path = tmp_path / "policy.json"
    pol_path.write_text(json.dumps(starter_template("policy")), encoding="utf-8")
    assert main(["policy", "--input", str(pol_path)]) == 0
    out = capsys.readouterr().out
    assert "CHECK FIRST" in out
    assert "Contingency playbook" in out

    alloc_path = tmp_path / "alloc.json"
    alloc_path.write_text(json.dumps(starter_template("allocate")), encoding="utf-8")
    assert main(["allocate", "--input", str(alloc_path), "--max-projects", "1", "--json"]) == 0
    adata = json.loads(capsys.readouterr().out)
    assert len(adata["funded_decisions"]) == 1

    mcp_pol = handle_request(
        "tools/call",
        {"name": "evaluate_decision_policy", "arguments": starter_template("policy")},
    )
    assert json.loads(mcp_pol["content"][0]["text"])["verdict"] == "check_first"

    mcp_alloc = handle_request(
        "tools/call",
        {"name": "allocate_decision_portfolio", "arguments": starter_template("allocate")},
    )
    assert (
        json.loads(mcp_alloc["content"][0]["text"])["portfolio_optimum"]["certified_optimal"]
        is True
    )

    with pytest.raises(DecisionError):
        DecisionOption("bad", "Bad", upfront_cost_currency=-1.0)
    with pytest.raises(DecisionError):
        allocate_decision_portfolio([])
