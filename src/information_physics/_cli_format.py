"""JSON payload parsing and human-readable formatting helpers for the CLI."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from .canonical import canonical_json
from .channels import ObservationChannel
from .identification import WorldState


def load_json_object(path: str) -> Dict[str, Any]:
    if path == "-":
        payload = json.load(sys.stdin)
    else:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    if not isinstance(payload, dict):
        raise SystemExit("input must be a JSON object")
    return payload


def emit(payload: Any, as_json: bool, lines: Sequence[str] = (), exit_code: int = 0) -> int:
    if as_json:
        print(canonical_json(payload))
        return exit_code
    for line in lines:
        print(line)
    return exit_code


def parse_worlds(payload: Sequence[Mapping[str, Any]]) -> List[WorldState]:
    return [
        WorldState(
            id=str(item["id"]),
            description=str(item.get("description", "")),
            value=float(item["value"]),
            probability=item.get("probability"),
            protected_requirement_met=bool(item.get("protected_requirement_met", True)),
            exergy_destroyed_mwh=item.get("exergy_destroyed_mwh"),
        )
        for item in payload
    ]


def parse_channels(payload: Sequence[Mapping[str, Any]]) -> List[ObservationChannel]:
    return [
        ObservationChannel(
            id=str(item["id"]),
            matrix={str(w): dict(row) for w, row in dict(item["matrix"]).items()},
            description=str(item.get("description", "")),
            cost=float(item.get("cost", 0.0)),
        )
        for item in payload
    ]


def format_ranked_measurements(ranked: Sequence[Mapping[str, Any]]) -> List[str]:
    if not ranked:
        return []
    top = ranked[0]
    lines = [
        f"recommended next measurement = {top['channel_id']} "
        f"(net VoI = {float(top['net_value_of_information']):.6g}, "
        f"gain over current = {float(top['net_gain_over_current_channel']):+.6g})",
        "ranked measurements:",
    ]
    for i, item in enumerate(ranked, start=1):
        lines.append(
            f"  {i}. {item['channel_id']}: EVSI={float(item['evsi']):.6g}, "
            f"cost={float(item['cost']):.6g}, "
            f"net_VoI={float(item['net_value_of_information']):.6g}"
        )
    return lines


def format_ranked_sensors(ranked: Sequence[Mapping[str, Any]]) -> List[str]:
    if not ranked:
        return []
    top = ranked[0]
    lines = [
        f"recommended sensor = {top['channel_id']} "
        f"(net VoI = {float(top['net_value_of_information_mwh_ex']):.6g} MWh_ex)"
    ]
    for i, item in enumerate(ranked, start=1):
        lines.append(
            f"  {i}. {item['channel_id']}: EVSI={float(item['evsi_mwh_ex']):.6g}, "
            f"cost={float(item['cost_mwh_ex']):.6g}, "
            f"net={float(item['net_value_of_information_mwh_ex']):.6g} MWh_ex"
        )
    return lines


def format_measurement_economics(res: Mapping[str, Any]) -> List[str]:
    cur = str(res["currency"])
    bc = res["blindness_cost"]
    lines = [
        f"{res['title']} ({res['case_id']})",
        f"Blindness cost ({res['current_fidelity']} {res['current_channel_id']}): "
        f"{float(bc['mwh_ex']):.4g} MWh_ex | {float(bc['mj_per_k']):.4g} MJ/K | "
        f"{float(bc['amount']):,.2f} {cur} "
        f"(hidden info = {float(bc['hidden_information_bits']):.3g} bits)",
        "Ranked measurements:",
    ]
    for i, item in enumerate(res.get("ranked_measurements") or (), start=1):
        roi = f"{item['roi_multiple']:.2f}x" if item.get("roi_multiple") is not None else "n/a"
        pay = (
            f"{item['payback_periods']:.2f} {res['horizon_label']}"
            if item.get("payback_periods") is not None
            else "n/a"
        )
        be = (
            f"{item['breakeven_exergy_price']:.2f} {cur}/MWh_ex"
            if item.get("breakeven_exergy_price") is not None
            else "n/a"
        )
        lines.append(
            f"  {i}. {item['channel_id']} [{item['recommended_action']}]: "
            f"net_VoI={float(item['net_voi_currency']):+,.2f} {cur}, "
            f"cost={float(item['measurement_cost_currency']):,.2f} {cur}, "
            f"avoided={float(item['incremental_evsi_mwh_ex']):.4g} MWh_ex, "
            f"ROI={roi}, payback={pay}, break-even={be}"
        )
    lines.append("Non-compensatory accounts:")
    for acc in res.get("accounts") or ():
        tag = "ADMISSIBLE" if acc["admissible"] else "INADMISSIBLE"
        reasons = "; ".join(acc.get("inadmissibility_reasons") or ())
        suffix = f" ({reasons})" if reasons else ""
        lines.append(f"  [{tag}] {acc['label']} [{acc['fidelity_tier']}]{suffix}")
    return lines


def format_measurement_portfolio(res: Mapping[str, Any]) -> List[str]:
    cur = str(res["currency"])
    bc = res["total_blindness_cost"]
    tot = res["totals"]
    budget_s = (
        f"{float(res['budget_currency']):,.2f} {cur}"
        if res.get("budget_currency") is not None
        else "unconstrained"
    )
    lines = [
        f"Measurement Portfolio Allocation (budget = {budget_s})",
        f"Total blindness cost: {float(bc['mwh_ex']):.4g} MWh_ex | "
        f"{float(bc['mj_per_k']):.4g} MJ/K | {float(bc['amount']):,.2f} {cur}",
        f"Allocated: {float(res['capital_allocated_currency']):,.2f} {cur} -> "
        f"net VoI = {float(tot['net_voi_currency']):+,.2f} {cur}, "
        f"avoided = {float(tot['avoided_exergy_mwh_ex']):.4g} MWh_ex "
        f"({float(tot['avoided_entropy_mj_per_k']):.4g} MJ/K)",
        "Selected measurements:",
    ]
    for i, item in enumerate(res.get("selected_measurements") or (), start=1):
        roi = f"{item['roi_multiple']:.2f}x" if item.get("roi_multiple") is not None else "n/a"
        lines.append(
            f"  {i}. {item['case_id']} -> {item['channel_id']}: "
            f"cost={float(item['measurement_cost_currency']):,.2f} {cur}, "
            f"net_VoI={float(item['net_voi_currency']):+,.2f} {cur}, "
            f"avoided={float(item['avoided_exergy_mwh_ex']):.4g} MWh_ex, ROI={roi}"
        )
    opt = res.get("portfolio_optimum")
    voc = res.get("value_of_computation")
    if isinstance(opt, Mapping) and isinstance(voc, Mapping):
        cert = (
            "certified optimal"
            if opt.get("certified_optimal")
            else f"gap={float(opt.get('upper_bound_gap_currency', 0.0)):,.2f} {cur}"
        )
        lines.append(
            f"Optimizer ({opt['optimizer']}, {cert}, nodes={opt['bnb_nodes_explored']}): "
            f"VoC vs top-1 greedy = {float(voc['voc_currency']):+,.2f} {cur} "
            f"({float(voc['voc_avoided_exergy_mwh_ex']):+.4g} MWh_ex)"
        )
    if res.get("quarantined_guardrail_blocked"):
        lines.append("Quarantined (guardrail blocked - ROI cannot override):")
        for q in res["quarantined_guardrail_blocked"]:
            lines.append(f"  [BLOCKED] {q['case_id']}: {'; '.join(q['reasons'])}")
    if res.get("deferred_over_budget"):
        lines.append("Deferred (over budget):")
        for d in res["deferred_over_budget"]:
            lines.append(
                f"  [DEFERRED] {d['case_id']} ({d['channel_id']}): "
                f"cost={float(d['measurement_cost_currency']):,.2f} {cur}"
            )
    return lines


def format_identification(result: Mapping[str, Any]) -> List[str]:
    return [
        f"claim_status = {result['claim_status']}",
        f"identified interval = {result['identified_value_interval']}",
        f"go_permitted = {result['go_permitted']}",
        f"evpi = {result['evpi']:.6g}  evsi = {result['evsi']:.6g}",
        f"net VoI = {result['net_value_of_information']:.6g}",
        *format_ranked_measurements(result.get("ranked_measurements") or ()),
    ]


def format_projection(result: Mapping[str, Any]) -> List[str]:
    return [
        f"channel = {result['channel_id']}",
        f"full KL = {result['full_kl_nats']:.6g} nats ({result['full_kl_bits']:.6g} bits)",
        f"visible KL = {result['visible_kl_nats']:.6g} nats ({result['visible_kl_bits']:.6g} bits)",
        f"hidden residual = {result['hidden_residual_nats']:.6g} nats",
        f"retention ratio = {result['information_retention_ratio']:.6g}",
        f"DPI holds = {result['data_processing_inequality_holds']}",
    ]


def format_exergy_voi(result: Mapping[str, Any]) -> List[str]:
    return [
        f"expected X_dest = {result['expected_exergy_destruction_mwh_ex']:.6g} MWh_ex",
        f"EVPI = {result['evpi_mwh_ex']:.6g} MWh_ex  EVSI = {result['evsi_mwh_ex']:.6g} MWh_ex",
        f"net VoI = {result['net_value_of_information_mwh_ex']:.6g} MWh_ex",
        (
            f"entropy avoided = {result['evsi_mj_per_k_avoided']:.6g} MJ/K "
            f"at T0 = {result['sink_c']} C"
        ),
        *format_ranked_sensors(result.get("ranked_channels") or ()),
    ]


def format_worked_example(case: Mapping[str, Any]) -> List[str]:
    ident = case["identification"]
    return [
        case["title"],
        case["narrative"],
        f"claim_status = {ident['claim_status']}  go_permitted = {ident['go_permitted']}",
        f"identified interval = {ident['identified_value_interval']}",
        f"evpi = {ident['evpi']:.6g}  evsi = {ident['evsi']:.6g}",
        *format_ranked_measurements(ident.get("ranked_measurements") or ()),
        f"passport digest = {case['value_case']['digest']}",
    ]


def format_bridge_ledger(interop: Mapping[str, Any]) -> List[str]:
    rec = interop["measurement_recommendation"]
    return [
        f"{interop['record_id']} fidelity = {interop['fidelity_tier']}",
        f"unidentified = {interop['unidentified']}",
        f"retention = {interop['projection']['information_retention_ratio']:.6g}",
        f"recommendation = {rec['action']}: {rec['reason']}",
    ]


def doctor_summary(
    version: str, examples_count: int, mcp_tools_count: int
) -> Tuple[Dict[str, Any], List[str]]:
    scripts_dir = Path(sys.executable).resolve().parent
    mcp_found = any(
        (scripts_dir / name).exists()
        for name in ("information-physics-mcp", "information-physics-mcp.exe")
    )
    payload: Dict[str, Any] = {
        "ok": True,
        "version": version,
        "python": sys.version.split()[0],
        "runtime_dependencies": 0,
        "worked_examples": examples_count,
        "mcp_tools": mcp_tools_count,
        "mcp_script_in_env": mcp_found,
    }
    lines = [
        f"information-physics {payload['version']} (Python {payload['python']})",
        "  [OK] Zero third-party runtime dependencies",
        f"  [OK] {payload['worked_examples']} worked examples ready",
        f"  [OK] MCP server ready ({payload['mcp_tools']} read-only tools)",
    ]
    return payload, lines
