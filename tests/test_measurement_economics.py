"""Tests for Measurement Economics (Angle #2) and Non-Compensatory Accounting (Angle #4)."""

from __future__ import annotations

import json
import math

import pytest

from information_physics import (
    AccountError,
    MeasurementError,
    WorldState,
    account_portfolio_summary,
    blind_channel,
    build_real_value_account,
    price_measurement,
    rank_measurement_portfolio,
    render_value_case_report,
    run_worked_example,
    sensor_channel,
    starter_template,
)
from information_physics.cli import main
from information_physics.mcp_server import handle_request


def _steam_worlds():
    return [
        WorldState("steam_180C", "180 C header", 30.0, 0.5, True, exergy_destroyed_mwh=140.0),
        WorldState("steam_300C", "300 C header", 60.0, 0.5, True, exergy_destroyed_mwh=40.0),
    ]


def test_named_guardrails_block_admissibility_even_with_high_cash_flow():
    breached = build_real_value_account(
        id="acc:breach",
        label="High-profit steam project with pressure breach",
        account_type="intervention_change",
        affected_party="plant_operator",
        unit="MWh_ex",
        currency="USD",
        fidelity_tier="F2",
        dimensions={
            "financial_cash_flow": 500_000.0,
            "exergy_destruction_avoided_mwh_ex": 250.0,
        },
        guardrails={"boiler_pressure_limit": False, "osha_thermal_safety": True},
    )
    assert breached.admissible is False
    assert any("boiler_pressure_limit" in r for r in breached.inadmissibility_reasons)
    assert breached.protected_threshold_met is False

    unverified = build_real_value_account(
        id="acc:unverified",
        label="Project with unverified permit",
        account_type="intervention_change",
        affected_party="plant_operator",
        unit="MWh_ex",
        fidelity_tier="F2",
        guardrails={"epa_air_permit": None},
    )
    assert unverified.admissible is False
    assert any("epa_air_permit" in r for r in unverified.inadmissibility_reasons)

    verified = build_real_value_account(
        id="acc:ok",
        label="Verified project",
        account_type="intervention_change",
        affected_party="plant_operator",
        unit="MWh_ex",
        currency="USD",
        fidelity_tier="F2",
        dimensions={"financial_cash_flow": 12_000.0, "exergy_destruction_avoided_mwh_ex": 60.0},
        guardrails={"boiler_pressure_limit": True, "osha_thermal_safety": True},
    )
    assert verified.admissible is True
    disclosure = verified.disclosure_summary()
    assert disclosure["priced_financial"] == {"financial_cash_flow": 12_000.0}
    assert disclosure["quantified_unpriced_physical"] == {"exergy_destruction_avoided_mwh_ex": 60.0}
    assert disclosure["unresolved_f0"] is False
    assert disclosure["shadow_prices_invented"] is False

    summary = account_portfolio_summary([breached, verified])
    assert summary["fidelity_counts"] == {"F2": 2}
    assert len(summary["blocked_accounts"]) == 1
    assert summary["blocked_accounts"][0]["id"] == "acc:breach"


def test_named_guardrail_rejects_non_bool():
    with pytest.raises(AccountError):
        build_real_value_account(
            id="bad",
            label="Bad guardrail",
            account_type="asset_state",
            affected_party="operator",
            unit="MWh_ex",
            fidelity_tier="F2",
            guardrails={"limit": "yes"},  # type: ignore[dict-item]
        )


def test_price_measurement_computes_exact_blindness_roi_payback_and_breakeven():
    worlds = _steam_worlds()
    blind = blind_channel([w.id for w in worlds], id="nameplate_only")
    sensor = sensor_channel("thermocouple", worlds, accuracy=0.95, cost=1_500.0)
    audit = sensor_channel("full_audit", worlds, accuracy=1.0, cost=9_000.0)

    res = price_measurement(
        case_id="steam-test",
        title="Steam header telemetry",
        worlds=worlds,
        current_channel=blind,
        candidate_measurements=[sensor, audit],
        exergy_price_per_mwh_ex=100.0,
        currency="USD",
        guardrails={"boiler_pressure_limit": True},
    )
    # Prior baseline = 0.5*140 + 0.5*40 = 90; best single-world mitigation = 70 -> EVPI = 20 MWh_ex
    assert math.isclose(res.blindness_cost_mwh_ex, 20.0, rel_tol=1e-9)
    assert math.isclose(res.blindness_cost_currency, 2_000.0, rel_tol=1e-9)
    assert res.blindness_cost_mj_per_k > 0.0

    top = res.recommended_measurement
    assert top is not None
    assert top["channel_id"] == "thermocouple"
    assert top["recommended_action"] == "deploy"
    # 0.95 * 20 MWh_ex = 19 MWh_ex -> gross = $1,900, cost = $1,500, net = +$400
    assert math.isclose(top["incremental_evsi_mwh_ex"], 19.0, rel_tol=1e-9)
    assert math.isclose(top["gross_savings_currency"], 1_900.0, rel_tol=1e-9)
    assert math.isclose(top["net_voi_currency"], 400.0, rel_tol=1e-9)
    assert math.isclose(top["roi_multiple"], 1900.0 / 1500.0, rel_tol=1e-9)
    assert math.isclose(top["payback_periods"], 1500.0 / 1900.0, rel_tol=1e-9)
    assert math.isclose(top["breakeven_exergy_price"], 1500.0 / 19.0, rel_tol=1e-9)

    assert res.status_quo_account.admissible is False
    assert res.recommended_account is not None
    assert res.recommended_account.admissible is True
    assert res.recommended_account.currency == "USD"


def test_price_measurement_blocks_guardrail_breach_regardless_of_dollar_roi():
    worlds = [
        WorldState("safe", "safe high waste", 0.0, 0.5, True, exergy_destroyed_mwh=300.0),
        WorldState("unsafe", "safety breach", 0.0, 0.5, False, exergy_destroyed_mwh=200.0),
    ]
    blind = blind_channel(["safe", "unsafe"], id="blind")
    # Imperfect sensor emits "unresolved" from both worlds, so it cannot isolate unsafe.
    noisy = sensor_channel("noisy_sensor", worlds, accuracy=0.90, cost=100.0)
    clean = sensor_channel("certified_interlock", worlds, accuracy=1.0, cost=2_000.0)

    res = price_measurement(
        case_id="safety-test",
        title="High-pressure vessel telemetry",
        worlds=worlds,
        current_channel=blind,
        candidate_measurements=[noisy, clean],
        exergy_price_per_mwh_ex=100.0,
    )
    by_id = {item["channel_id"]: item for item in res.ranked_measurements}
    assert by_id["noisy_sensor"]["guardrail_cleared"] is False
    assert by_id["noisy_sensor"]["recommended_action"] == "blocked_by_guardrail"
    assert by_id["certified_interlock"]["guardrail_cleared"] is True
    assert by_id["certified_interlock"]["recommended_action"] == "deploy"
    # Admissible certified interlock MUST outrank blocked noisy sensor even though noisy is cheaper
    assert res.recommended_measurement["channel_id"] == "certified_interlock"


def test_rank_measurement_portfolio_allocates_budget_and_quarantines_blocked_cases():
    w1 = _steam_worlds()
    c1 = price_measurement(
        case_id="boiler-1",
        title="Boiler 1 thermocouple",
        worlds=w1,
        current_channel=blind_channel([w.id for w in w1], id="f0"),
        candidate_measurements=[sensor_channel("tc_1", w1, accuracy=1.0, cost=1_000.0)],
        exergy_price_per_mwh_ex=200.0,  # gross $4,000, net $3,000, ratio 3.0x
    )
    c2 = price_measurement(
        case_id="chiller-2",
        title="Chiller 2 meter",
        worlds=w1,
        current_channel=blind_channel([w.id for w in w1], id="f0"),
        candidate_measurements=[sensor_channel("meter_2", w1, accuracy=1.0, cost=3_000.0)],
        exergy_price_per_mwh_ex=200.0,  # gross $4,000, net $1,000, ratio 0.33x
    )
    c_blocked = price_measurement(
        case_id="reactor-blocked",
        title="Unpermitted stream",
        worlds=w1,
        current_channel=blind_channel([w.id for w in w1], id="f0"),
        candidate_measurements=[sensor_channel("cheap_probe", w1, accuracy=1.0, cost=100.0)],
        exergy_price_per_mwh_ex=500.0,
        guardrails={"safety_interlock_certified": False},
    )

    plan = rank_measurement_portfolio([c1, c2, c_blocked], budget_currency=2_000.0)
    assert [s["case_id"] for s in plan["selected_measurements"]] == ["boiler-1"]
    assert [d["case_id"] for d in plan["deferred_over_budget"]] == ["chiller-2"]
    assert [q["case_id"] for q in plan["quarantined_guardrail_blocked"]] == ["reactor-blocked"]
    assert math.isclose(plan["capital_allocated_currency"], 1_000.0)
    assert math.isclose(plan["budget_remaining_currency"], 1_000.0)
    assert plan["accounting_summary"]["inadmissible_count"] == 2  # deferred F0 + quarantined


def test_cli_mcp_and_flagship_data_center_example(tmp_path, capsys):
    case = run_worked_example("data_center_cooling_telemetry")
    assert case["measurement_economics"]["recommended_measurement"]["channel_id"] == (
        "return_header_rtd_array"
    )
    md = render_value_case_report(case, fmt="markdown")
    assert "Measurement Economics" in md

    measure_path = tmp_path / "measure.json"
    measure_path.write_text(json.dumps(starter_template("measure")), encoding="utf-8")
    assert main(["measure", "--input", str(measure_path)]) == 0
    out = capsys.readouterr().out
    assert "Blindness cost" in out
    assert "Non-compensatory accounts" in out

    budget_path = tmp_path / "budget.json"
    budget_path.write_text(json.dumps(starter_template("budget")), encoding="utf-8")
    assert main(["budget", "--input", str(budget_path), "--budget", "5000", "--json"]) == 0
    bdata = json.loads(capsys.readouterr().out)
    assert bdata["budget_currency"] == 5000.0
    assert len(bdata["selected_measurements"]) == 1

    mcp_res = handle_request(
        "tools/call",
        {"name": "price_measurement", "arguments": starter_template("measure")},
    )
    parsed = json.loads(mcp_res["content"][0]["text"])
    assert parsed["recommended_measurement"]["recommended_action"] == "deploy"

    mcp_port = handle_request(
        "tools/call",
        {"name": "rank_measurement_portfolio", "arguments": starter_template("budget")},
    )
    parsed_port = json.loads(mcp_port["content"][0]["text"])
    assert len(parsed_port["selected_measurements"]) == 2


def test_sensor_channel_validation():
    with pytest.raises(MeasurementError):
        sensor_channel("bad", _steam_worlds(), accuracy=1.5)
