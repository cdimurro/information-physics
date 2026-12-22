"""price_measurement, rank_measurements, render_decision_brief and value_exergy_match."""

from __future__ import annotations

import copy

import pytest

from information_physics import (
    TEMPLATES,
    ValidationError,
    allocate_portfolio,
    audit_evidence,
    evaluate_case,
    price_measurement,
    rank_measurements,
    render_decision_brief,
    seal_passport,
    value_exergy_match,
)
from information_physics.mcp_server import handle_request

# Hand calculation for the priced starter case: the check says "favorable" and we commit.
# 0.6 * 0.95 * (180000 - 100000) + 0.4 * 0.05 * (30000 - 100000) = 45600 - 1400.
HAND_PRICE = 44200.0


def _priced_case(cost=5000):
    case = copy.deepcopy(TEMPLATES["price_measurement"]["case"])
    case["candidate_channels"][0]["cost"]["amount"] = cost
    return case


def test_price_matches_hand_calculation():
    out = price_measurement({"case": _priced_case()})
    assert out["channel_id"] == "field_test"
    assert out["max_price_low"] == pytest.approx(HAND_PRICE)
    assert out["max_price_high"] == pytest.approx(HAND_PRICE)
    assert out["value_after_cost_low"] == pytest.approx(HAND_PRICE - 5000)
    assert out["worth_listed_cost"] is True


@pytest.mark.parametrize("cost", [0, 1000, HAND_PRICE - 1, HAND_PRICE + 1, 90000])
def test_price_is_where_evaluate_case_changes_its_mind(cost):
    case = _priced_case(cost)
    priced = price_measurement({"case": case})
    assert priced["max_price_low"] == pytest.approx(HAND_PRICE)
    recommends = evaluate_case(case)["recommended_channel_id"] == "field_test"
    assert recommends is (cost < HAND_PRICE)
    assert priced["worth_listed_cost"] is recommends


def test_interval_values_give_a_price_range():
    case = _priced_case()
    favorable = case["actions"][1]["outcomes_by_world"]["favorable"][0]
    favorable["capture"]["amount"] = {"low": 160000, "high": 200000}
    out = price_measurement({"case": case})
    assert out["max_price_low"] == pytest.approx(HAND_PRICE - 0.57 * 20000)
    assert out["max_price_high"] == pytest.approx(HAND_PRICE + 0.57 * 20000)


def test_undecided_act_now_is_not_priced_against_zero():
    case = {
        "id": "two-ways",
        "worlds": [{"id": "x", "probability": 0.5}, {"id": "y", "probability": 0.5}],
        "current_channel": {"id": "c", "kind": "current", "observes": {"mode": "blind"}},
        "candidate_channels": [
            {
                "id": "check",
                "cost": {"amount": 10},
                "observes": {"mode": "accuracy", "value": 1.0},
            }
        ],
        "actions": [
            {
                "id": "a",
                "capital": 0,
                "outcomes_by_world": {"x": [_gain(100, 110)], "y": [_gain(50, 60)]},
            },
            {
                "id": "b",
                "capital": 0,
                "outcomes_by_world": {"x": [_gain(50, 60)], "y": [_gain(100, 110)]},
            },
        ],
    }
    assert evaluate_case(case)["verdict"] == "indeterminate_interval"
    out = price_measurement({"case": case})
    # Acting now is worth [75, 85] and checking first [100, 110], so the check is worth [15, 35].
    assert (out["max_price_low"], out["max_price_high"]) == (15.0, 35.0)
    assert out["worth_listed_cost"] is True


def _gain(low, high):
    amount = {"low": low, "high": high}
    return {"party": "operator", "kind": "change", "capture": {"amount": amount, "currency": "USD"}}


def test_rank_orders_by_value_after_cost_and_agrees_with_the_verdict():
    case = copy.deepcopy(TEMPLATES["rank_measurements"]["case"])
    out = rank_measurements({"case": case})
    assert [r["channel_id"] for r in out["ranking"]] == ["field_test", "desk_review"]
    assert [r["rank"] for r in out["ranking"]] == [1, 2]
    assert out["recommended_channel_id"] == "field_test"
    desk = out["ranking"][1]
    assert desk["max_price_low"] == 0.0 and desk["worth_listed_cost"] is False


def test_price_needs_a_channel_id_when_there_are_several():
    case = copy.deepcopy(TEMPLATES["rank_measurements"]["case"])
    with pytest.raises(ValidationError, match="set channel_id"):
        price_measurement({"case": case})


@pytest.mark.parametrize("tool", [price_measurement, rank_measurements])
def test_measurement_tools_reject_cases_without_checks(tool):
    case = _priced_case()
    case["candidate_channels"] = []
    with pytest.raises(ValidationError, match="candidate_channels"):
        tool({"case": case})
    with pytest.raises(ValidationError, match="unrecognized"):
        tool({"case": case, "cases": []})


@pytest.mark.parametrize(
    "result",
    [
        evaluate_case(TEMPLATES["evaluate_case"]),
        allocate_portfolio(TEMPLATES["allocate_portfolio"]),
        allocate_portfolio(
            {
                "cases": TEMPLATES["allocate_portfolio"]["cases"],
                "periods": [{"id": "y1", "budget_currency": 150000}],
            }
        ),
        seal_passport(TEMPLATES["seal_passport"]),
    ],
    ids=["case", "portfolio", "phased", "passport"],
)
def test_brief_renders_every_supported_result(result):
    markdown = render_decision_brief({"payload": result})
    assert markdown["format"] == "markdown" and markdown["content"].startswith("# ")
    html = render_decision_brief({"payload": result, "format": "html"})
    assert html["content"].startswith("<!doctype html>")


def test_brief_rejects_inputs_it_cannot_show():
    with pytest.raises(ValidationError, match="evaluate_case"):
        render_decision_brief({"payload": TEMPLATES["evaluate_case"]})
    with pytest.raises(ValidationError, match="evaluate_case"):
        render_decision_brief({"payload": audit_evidence(TEMPLATES["audit_evidence"])})
    with pytest.raises(ValueError, match="unsupported report format"):
        render_decision_brief(
            {"payload": evaluate_case(TEMPLATES["evaluate_case"]), "format": "pdf"}
        )


def test_ledger_record_becomes_a_runnable_case_and_keeps_unknowns_blind():
    request = copy.deepcopy(TEMPLATES["value_exergy_match"])
    out = value_exergy_match(request)
    assert out["kind"] == "case"
    assert evaluate_case(out["case"])["verdict"] == "commit_now"
    request["ledger_record"] = {"record_id": "r", "thermal_energy_mwh": 12000}
    blind = value_exergy_match(request)["case"]
    assert blind["current_channel"]["observes"] == {"mode": "blind"}


def test_match_becomes_an_outcome_that_evaluate_case_accepts():
    out = value_exergy_match(
        {"match": {"exergy_destruction_avoided_mwh": 100, "financial_savings_currency": 5000}}
    )
    assert out["kind"] == "value_vector"
    case = copy.deepcopy(TEMPLATES["evaluate_case"])
    case["actions"][1]["outcomes_by_world"] = {
        "adverse": [out["value_vector"]],
        "favorable": [out["value_vector"]],
    }
    assert evaluate_case(case)["case_id"] == "starter-case"


def test_ledger_symbiosis_match_is_accepted_with_its_own_field_name():
    # Shape of one entry in Exergy Ledger's match_symbiosis output.
    out = value_exergy_match(
        {
            "match": {
                "source_name": "Steel reheat furnace",
                "sink_name": "Food plant",
                "matched_heat_mwh": 1000.0,
                "exergy_destroyed_avoided_mwh": 1100.0,
                "fidelity_tier": "F2",
            }
        }
    )
    real = {e["metric"]: e for e in out["value_vector"]["real"]}
    assert real["exergy_destruction_avoided"]["amount"] == 1100.0
    assert real["exergy_destruction_avoided"]["fidelity"] == "F2"


@pytest.mark.parametrize(
    "request_, message",
    [
        ({}, "exactly one"),
        ({"match": {}, "ledger_record": {}}, "exactly one"),
        ({"match": {"exergy_destruction_avoided_mwh": 1}, "sensor_cost": 1}, "only to"),
        ({"ledger_record": {"thermal_energy_mwh": 1}}, "also needs"),
        (
            {
                "ledger_record": {"thermal_energy_mwh": 1},
                "exergy_price_per_mwh": 1,
                "retrofit_capital": -1,
                "sensor_cost": 1,
            },
            ">= 0",
        ),
    ],
)
def test_exergy_handoff_rejects_bad_requests(request_, message):
    with pytest.raises(ValidationError, match=message):
        value_exergy_match(request_)


def test_new_tools_are_served_over_mcp():
    names = [t["name"] for t in handle_request("tools/list", {})["tools"]]
    assert len(names) == 10
    for name in (
        "price_measurement",
        "rank_measurements",
        "render_decision_brief",
        "value_exergy_match",
    ):
        called = handle_request("tools/call", {"name": name, "arguments": TEMPLATES[name]})
        assert called["isError"] is False
