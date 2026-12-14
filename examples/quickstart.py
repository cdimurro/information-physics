"""60-second runnable quickstart for Information Physics v0.2.0.

Demonstrates the Physical-Economic Decision Engine for Real-World Capital
Allocation and AI Agents using only the public Python API:
  1. Single-project decision policy: act_now vs. check_first contingency playbook
     with non-compensatory guardrail disqualification.
  2. Multi-project capital allocation: exact MCKP jointly selecting check_first
     and act_now tiers while quarantining guardrail-blocked projects.
  3. Standalone F0 measurement blindness cost & sensor ROI in MWh_ex, MJ/K, USD.
  4. Tamper-evident SHA-256 non-compensatory Value Case passport.
"""

from __future__ import annotations

from information_physics import (
    DecisionOption,
    WorldState,
    allocate_decision_portfolio,
    blind_channel,
    evaluate_decision_policy,
    export_value_case,
    price_measurement,
    sensor_channel,
    verify_value_case,
)


def main() -> None:
    # 1. Single-project closed-loop decision policy: act_now vs. check_first
    worlds = [
        WorldState("steam_180C", "saturated 180 C header", 0.0, 0.45),
        WorldState("steam_260C", "superheated 260 C header", 0.0, 0.35),
        WorldState("steam_340C", "superheated 340 C header", 0.0, 0.20),
    ]
    options = [
        DecisionOption(
            id="install_heat_pump",
            label="Install industrial high-temp heat pump",
            upfront_cost_currency=150_000.0,
            financial_payoff_by_world={
                "steam_180C": 320_000.0,
                "steam_260C": 185_000.0,
                "steam_340C": 90_000.0,
            },
            exergy_avoided_by_world={
                "steam_180C": 310.0,
                "steam_260C": 160.0,
                "steam_340C": 40.0,
            },
            guardrails_by_world={
                "steam_180C": {"compressor_discharge_limit": True},
                "steam_260C": {"compressor_discharge_limit": True},
                "steam_340C": {"compressor_discharge_limit": False},
            },
        ),
        DecisionOption(
            id="install_economizer",
            label="Install condensing flue economizer",
            upfront_cost_currency=65_000.0,
            financial_payoff_by_world={
                "steam_180C": 95_000.0,
                "steam_260C": 140_000.0,
                "steam_340C": 135_000.0,
            },
            exergy_avoided_by_world={
                "steam_180C": 80.0,
                "steam_260C": 145.0,
                "steam_340C": 130.0,
            },
            guardrails={"compressor_discharge_limit": True},
        ),
        DecisionOption(
            id="do_nothing",
            label="Keep current boiler operation",
            upfront_cost_currency=0.0,
            financial_payoff_by_world={"steam_180C": 0.0, "steam_260C": 0.0, "steam_340C": 0.0},
            is_safe_fallback=True,
        ),
    ]
    boiler = evaluate_decision_policy(
        case_id="boiler-retrofit",
        title="Boiler heat-pump vs. economizer retrofit",
        worlds=worlds,
        options=options,
        checks=[
            sensor_channel("header_thermocouple_audit", worlds, accuracy=1.0, cost=2_200.0),
        ],
        currency="USD",
    )
    print("=== 1. Real-World Decision Policy ===")
    print(boiler.summary)
    print("Disqualified blind options:", [d["option_id"] for d in boiler.disqualified_options])
    for step in boiler.recommended_playbook:
        print(
            f"  If {step['signal']} ({step['signal_probability']:.0%}) -> "
            f"{step['recommended_option_id']}"
        )

    # 2. Multi-project capital allocation via Lean-verified exact MCKP
    dc_worlds = [
        WorldState("warm_52C", "52 C liquid return", 0.0, 0.60),
        WorldState("cool_36C", "36 C return", 0.0, 0.40),
    ]
    cooling = evaluate_decision_policy(
        case_id="cooling-loop-upgrade",
        title="Data-center cooling loop smart bypass",
        worlds=dc_worlds,
        options=[
            DecisionOption(
                id="smart_bypass_valves",
                label="Install automated return-loop bypass valves",
                upfront_cost_currency=75_000.0,
                financial_payoff_by_world={"warm_52C": 195_000.0, "cool_36C": 125_000.0},
                exergy_avoided_by_world={"warm_52C": 240.0, "cool_36C": 120.0},
                guardrails={"ashrae_rack_thermal_limit": True},
            ),
            DecisionOption(
                id="full_chiller_swap",
                label="Replace chiller bank",
                upfront_cost_currency=175_000.0,
                financial_payoff_by_world={"warm_52C": 315_000.0, "cool_36C": 225_000.0},
                exergy_avoided_by_world={"warm_52C": 360.0, "cool_36C": 200.0},
                guardrails={"ashrae_rack_thermal_limit": True},
            ),
        ],
        currency="USD",
    )
    blocked = evaluate_decision_policy(
        case_id="unpermitted-flare-turbine",
        title="Unpermitted high-pressure flare expander",
        worlds=dc_worlds,
        options=[
            DecisionOption(
                id="flare_expander",
                label="Install flare expander",
                upfront_cost_currency=40_000.0,
                financial_payoff_by_world={"warm_52C": 220_000.0, "cool_36C": 190_000.0},
                exergy_avoided_by_world={"warm_52C": 320.0, "cool_36C": 280.0},
                guardrails={"relief_valve_safety_certified": False},
            ),
        ],
        currency="USD",
    )
    plan = allocate_decision_portfolio(
        [boiler, cooling, blocked],
        budget_currency=190_000.0,
    )
    print("\n=== 2. Exact MCKP Capital Allocation ($190,000 cap) ===")
    for item in plan["funded_decisions"]:
        target = item["option_id"] if item["mode"] == "act_now" else f"check:{item['check_id']}"
        print(
            f"  {item['case_id']} [{item['mode']}] -> {target}: "
            f"capital=${item['capital_allocated_currency']:,.0f}, "
            f"net=${item['expected_net_currency']:+,.0f}"
        )
    print(
        f"Certified optimal gain vs greedy: "
        f"${plan['value_of_computation']['voc_currency']:+,.0f} "
        f"| Quarantined: {[q['case_id'] for q in plan['quarantined_guardrail_blocked']]}"
    )

    # 3. Standalone F0 measurement blindness cost & sensor ROI
    blind_worlds = [
        WorldState("steam_180C", "saturated 180 C", 0.0, 0.40, True, exergy_destroyed_mwh=260.0),
        WorldState("steam_260C", "superheated 260 C", 0.0, 0.35, True, exergy_destroyed_mwh=150.0),
        WorldState("steam_340C", "superheated 340 C", 0.0, 0.25, True, exergy_destroyed_mwh=75.0),
    ]
    meas = price_measurement(
        case_id="steam-header-telemetry",
        title="Boiler steam header thermocouple",
        worlds=blind_worlds,
        current_channel=blind_channel([w.id for w in blind_worlds], id="nameplate_only"),
        candidate_measurements=[
            sensor_channel("header_thermocouple", blind_worlds, accuracy=0.95, cost=1_800.0),
        ],
        exergy_price_per_mwh_ex=110.0,
        currency="USD",
        guardrails={"boiler_pressure_limit": True},
    )
    print("\n=== 3. Cost of F0 Blindness ===")
    print(
        f"Blindness cost: {meas.blindness_cost_mwh_ex:.1f} MWh_ex | "
        f"{meas.blindness_cost_mj_per_k:.0f} MJ/K | ${meas.blindness_cost_currency:,.0f}"
    )

    # 4. Mint and verify a tamper-evident SHA-256 Value Case passport
    passport = export_value_case(
        case_id=boiler.case_id,
        title=boiler.title,
        accounts=list(boiler.accounts),
        provenance={"source": "examples/quickstart.py"},
    )
    check = verify_value_case(passport)
    print("\n=== 4. Non-Compensatory Value Case Passport ===")
    print("Valid:", check["valid"], "| SHA-256:", check["recomputed_digest"][:16] + "...")


if __name__ == "__main__":
    main()
