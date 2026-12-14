"""Tests for exact MCKP + Value of Computation (VoC) and Resource-Bounded Identifiability."""

from __future__ import annotations

import itertools
import json
import math
import random

import pytest

from information_physics import (
    ComplexityError,
    ComputeBudgetStep,
    MeasurementError,
    ObservationChannel,
    WorldState,
    blind_channel,
    canonical_json,
    evaluate_resource_bounded_identifiability,
    get_schema,
    price_measurement,
    rank_measurement_portfolio,
    sensor_channel,
    starter_template,
)
from information_physics._portfolio_opt import KnapsackOption
from information_physics._portfolio_voc import solve_measurement_mckp
from information_physics.cli import main
from information_physics.mcp_server import handle_request


def _brute_force_mckp(classes, budget, max_deployments):
    choices_per_class = [[None, *cls] for cls in classes]
    best = 0.0
    for combo in itertools.product(*choices_per_class):
        picked = [o for o in combo if o is not None]
        if max_deployments is not None and len(picked) > max_deployments:
            continue
        cost = math.fsum(o.cost for o in picked)
        if budget is not None and cost > budget + 1e-12:
            continue
        val = math.fsum(o.net_voi for o in picked)
        if val > best:
            best = val
    return best


def test_exact_mckp_matches_brute_force_across_40_random_instances_and_cardinality_caps():
    rng = random.Random(20260420)
    for trial in range(40):
        n_assets = rng.randint(3, 6)
        classes = []
        total_top_cost = 0.0
        for i in range(n_assets):
            k = rng.randint(1, 3)
            opts = []
            for j in range(k):
                cost = float(rng.randint(100, 3000))
                net = float(rng.randint(200, 6000))
                opts.append(
                    KnapsackOption(
                        case_idx=i,
                        case_id=f"asset-{i}",
                        title=f"Asset {i}",
                        channel_id=f"s-{i}-{j}",
                        cost=cost,
                        gross_savings=cost + net,
                        net_voi=net,
                        avoided_exergy_mwh_ex=net / 100.0,
                        avoided_entropy_mj_per_k=net / 10.0,
                        roi_multiple=(cost + net) / cost,
                        payback_periods=cost / (cost + net),
                    )
                )
            classes.append(opts)
            total_top_cost += max(o.cost for o in opts)

        budget = round(total_top_cost * rng.uniform(0.25, 0.75), 2)
        max_dep = None if trial % 2 == 0 else rng.randint(1, max(1, n_assets - 1))

        expected = _brute_force_mckp(classes, budget, max_dep)
        res = solve_measurement_mckp(
            classes, budget_currency=budget, max_deployments=max_dep, work_budget_units=50_000
        )
        opt = res["portfolio_optimum"]
        voc = res["value_of_computation"]

        assert opt["certified_optimal"] is True
        assert math.isclose(opt["optimal_net_voi_currency"], expected, rel_tol=1e-9, abs_tol=1e-9)
        assert math.isclose(opt["upper_bound_gap_currency"], 0.0, abs_tol=1e-9)
        assert voc["voc_currency"] >= -1e-12
        decomp = voc["decomposition"]
        assert math.isclose(
            decomp["ordering_gain_currency"] + decomp["multi_choice_option_gain_currency"],
            voc["voc_currency"],
            rel_tol=1e-9,
            abs_tol=1e-9,
        )


def test_multitier_portfolio_unlocks_positive_voc_and_matches_deployed_accounts():
    worlds = [
        WorldState("high", "high waste", 0.0, 0.5, True, exergy_destroyed_mwh=400.0),
        WorldState("low", "low waste", 0.0, 0.5, True, exergy_destroyed_mwh=100.0),
    ]
    # EVPI = 50 MWh_ex -> at $200/MWh_ex = $10,000 gross.
    # Cheap IoT (80% acc, $1,500): gross=$8,000, net=$6,500.
    # Flagship audit (100% acc, $3,400): gross=$10,000, net=$6,600 (asset top-1!).
    cases = [
        price_measurement(
            case_id=f"line-{i}",
            title=f"Steam line {i}",
            worlds=worlds,
            current_channel=blind_channel(["high", "low"], id="f0"),
            candidate_measurements=[
                sensor_channel(f"iot_{i}", worlds, accuracy=0.80, cost=1_500.0),
                sensor_channel(f"flagship_{i}", worlds, accuracy=1.0, cost=3_400.0),
            ],
            exergy_price_per_mwh_ex=200.0,
        )
        for i in range(4)
    ]
    blocked = price_measurement(
        case_id="blocked-flare",
        title="Unpermitted flare",
        worlds=worlds,
        current_channel=blind_channel(["high", "low"], id="f0"),
        candidate_measurements=[sensor_channel("cheap_probe", worlds, accuracy=1.0, cost=100.0)],
        exergy_price_per_mwh_ex=500.0,
        affected_party="flare_operator",
        guardrails={"relief_valve_certified": False},
    )

    # Budget = $6,000:
    # Legacy greedy_top1 only considers flagship ($3,400 each) -> fits 1 asset ($6,600 net).
    # Exact MCKP deploys 4 IoT sensors ($1,500 * 4 = $6,000) -> $26,000 net (+$19,400 VoC!).
    plan = rank_measurement_portfolio([*cases, blocked], budget_currency=6_000.0)
    assert len(plan["selected_measurements"]) == 4
    assert all(s["channel_id"].startswith("iot_") for s in plan["selected_measurements"])
    assert math.isclose(plan["totals"]["net_voi_currency"], 26_000.0, rel_tol=1e-9)
    assert plan["portfolio_optimum"]["certified_optimal"] is True
    voc = plan["value_of_computation"]
    assert math.isclose(voc["baseline_greedy_top1_net_voi_currency"], 6_600.0, rel_tol=1e-9)
    assert math.isclose(voc["voc_currency"], 19_400.0, rel_tol=1e-9)
    assert voc["voc_avoided_exergy_mwh_ex"] > 100.0
    assert [q["case_id"] for q in plan["quarantined_guardrail_blocked"]] == ["blocked-flare"]
    # Accounting summary must reflect the 4 deployed IoT accounts ($26,000), not flagship accounts!
    op_totals = plan["accounting_summary"]["vectors_by_party"]["facility_operator"]
    assert math.isclose(op_totals["financial_cash_flow"], 26_000.0, rel_tol=1e-9)

    # Bienstock cardinality cap max_deployments=2 picks 1 flagship + 1 IoT ($4,900 -> $13,100 net).
    capped = rank_measurement_portfolio(
        [*cases, blocked], budget_currency=6_000.0, max_deployments=2
    )
    assert len(capped["selected_measurements"]) == 2
    assert math.isclose(capped["totals"]["net_voi_currency"], 13_100.0, rel_tol=1e-9)

    # Determinism check
    plan2 = rank_measurement_portfolio([*cases, blocked], budget_currency=6_000.0)
    assert canonical_json(plan) == canonical_json(plan2)


def test_work_budget_truncation_preserves_sound_upper_bound():
    rng = random.Random(99)
    classes = []
    for i in range(14):
        base_c = float(rng.randint(200, 900))
        classes.append(
            [
                KnapsackOption(
                    i,
                    f"a-{i}",
                    f"A{i}",
                    f"s1-{i}",
                    base_c,
                    base_c * 2.1,
                    base_c * 1.1,
                    1.0,
                    10.0,
                    2.1,
                    0.5,
                ),
                KnapsackOption(
                    i,
                    f"a-{i}",
                    f"A{i}",
                    f"s2-{i}",
                    base_c + 300.0,
                    (base_c + 300.0) * 2.05,
                    (base_c + 300.0) * 1.05,
                    1.5,
                    15.0,
                    2.05,
                    0.5,
                ),
            ]
        )
    exact = solve_measurement_mckp(classes, budget_currency=4200.0, work_budget_units=50_000)
    bounded = solve_measurement_mckp(classes, budget_currency=4200.0, work_budget_units=1)
    assert exact["portfolio_optimum"]["certified_optimal"] is True
    assert (
        bounded["portfolio_optimum"]["upper_bound_currency"] + 1e-9
        >= exact["portfolio_optimum"]["optimal_net_voi_currency"]
    )
    assert bounded["portfolio_optimum"]["upper_bound_gap_currency"] >= 0.0


def test_rbi_monotonicity_minimum_budget_and_non_compensatory_gate():
    worlds = [
        WorldState("high_ok", "high profit safe", 120_000.0, 0.5, True),
        WorldState("low_ok", "marginal safe", 15_000.0, 0.25, True),
        WorldState("breach", "thermal limit breach", -90_000.0, 0.25, False),
    ]
    ch_b0 = blind_channel([w.id for w in worlds], id="blind_B0")
    ch_b100 = ObservationChannel(
        id="coarse_B100",
        matrix={
            "high_ok": {"clear": 1.0},
            "low_ok": {"ambiguous": 1.0},
            "breach": {"ambiguous": 1.0},
        },
    )
    ch_b1000 = sensor_channel("exact_B1000", worlds, accuracy=1.0)

    steps = [
        ComputeBudgetStep(0, ch_b0, compute_cost_currency=0.0, compute_energy_mwh_ex=0.0),
        ComputeBudgetStep(100, ch_b100, compute_cost_currency=250.0, compute_energy_mwh_ex=0.02),
        ComputeBudgetStep(1000, ch_b1000, compute_cost_currency=1500.0, compute_energy_mwh_ex=0.15),
    ]

    # Under authorized B=100: EVSI rises strongly (60,000 vs 0!) so net_voc is huge (+$59,750),
    # YET claim and protected worlds are NOT separated -> strictly INADMISSIBLE!
    under = evaluate_resource_bounded_identifiability(
        claim="dispatch clears positive net value under thermal limits",
        threshold=0.0,
        worlds=worlds,
        budget_steps=steps,
        authorized_budget_units=100,
    )
    assert under.monotone_evsi_verified is True
    assert under.minimum_identifying_budget_units == 1000
    assert under.minimum_decision_ready_budget_units == 1000
    assert under.active_budget_units == 100
    assert under.active_net_voc_currency > 50_000.0
    assert under.identifiable_within_authorized_budget is False
    assert under.protected_worlds_separated is False
    assert under.decision_ready is False
    assert under.account.admissible is False
    assert under.account.fidelity_tier == "F0"

    # Under authorized B=1000: claim & guardrails fully separated -> ADMISSIBLE & decision_ready!
    full = evaluate_resource_bounded_identifiability(
        claim="dispatch clears positive net value under thermal limits",
        threshold=0.0,
        worlds=worlds,
        budget_steps=steps,
        authorized_budget_units=1000,
    )
    assert full.identifiable_within_authorized_budget is True
    assert full.protected_worlds_separated is True
    assert full.decision_ready is True
    assert full.account.admissible is True
    assert math.isclose(full.computational_gap, 0.0, abs_tol=1e-9)
    assert full.active_compute_energy_mwh_ex == 0.15
    assert full.active_compute_entropy_mj_per_k > 0.0


def test_rbi_cli_mcp_schema_and_validation(tmp_path, capsys):
    assert "budget_steps" in get_schema("rbi")["required"]
    rbi_path = tmp_path / "rbi.json"
    rbi_path.write_text(json.dumps(starter_template("rbi")), encoding="utf-8")
    assert main(["rbi", "--input", str(rbi_path)]) == 0
    out = capsys.readouterr().out
    assert "Resource-Bounded Identifiability" in out
    assert "ADMISSIBLE" in out

    mcp_res = handle_request(
        "tools/call",
        {"name": "evaluate_resource_bounded_identifiability", "arguments": starter_template("rbi")},
    )
    parsed = json.loads(mcp_res["content"][0]["text"])
    assert parsed["decision_ready"] is True
    assert parsed["minimum_identifying_budget_units"] == 1000

    bud_path = tmp_path / "budget.json"
    bud_path.write_text(json.dumps(starter_template("budget")), encoding="utf-8")
    assert (
        main(
            [
                "budget",
                "--input",
                str(bud_path),
                "--max-deployments",
                "1",
                "--optimizer",
                "exact_mckp",
                "--json",
            ]
        )
        == 0
    )
    bdata = json.loads(capsys.readouterr().out)
    assert len(bdata["selected_measurements"]) == 1
    assert bdata["portfolio_optimum"]["max_deployments"] == 1

    with pytest.raises(ComplexityError):
        ComputeBudgetStep(-1, blind_channel(["a"], id="b"))
    with pytest.raises(MeasurementError):
        rank_measurement_portfolio(
            [
                price_measurement(
                    case_id="x",
                    title="x",
                    worlds=[WorldState("a", "a", 0.0, 1.0, True, exergy_destroyed_mwh=10.0)],
                    current_channel=blind_channel(["a"], id="f0"),
                    candidate_measurements=[],
                    exergy_price_per_mwh_ex=100.0,
                )
            ],
            optimizer="invalid_mode",
        )
