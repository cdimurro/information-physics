"""Plain-English CLI formatters for decision policies and capital portfolios."""

from __future__ import annotations

from typing import Any, List, Mapping


def format_decision_policy(res: Mapping[str, Any]) -> List[str]:
    """Render a decision policy evaluation as plain-English terminal lines."""
    cur = str(res["currency"])
    lines = [
        f"Analysis details for {res['case_id']!r}:",
        f"Expected net = {float(res['expected_net_currency']):+,.2f} {cur} | "
        f"expected capital = {float(res['expected_capital_currency']):,.2f} {cur} "
        f"(peak {float(res['peak_capital_currency']):,.2f} {cur}) | "
        f"avoided = {float(res['expected_exergy_avoided_mwh_ex']):.4g} MWh_ex "
        f"({float(res['expected_entropy_avoided_mj_per_k']):.4g} MJ/K)",
    ]
    if res["verdict"] == "check_first":
        lines.append(f"Contingency playbook after running {res['recommended_check_id']!r}:")
        for step in res.get("recommended_playbook") or ():
            prob = float(step["signal_probability"]) * 100.0
            lines.append(
                f"  - If signal == {step['signal']!r} ({prob:.1f}%): "
                f"screened option {step['recommended_option_id']!r} "
                f"(net={float(step['expected_net_currency']):+,.2f} {cur}, "
                f"avoided={float(step['expected_exergy_avoided_mwh_ex']):.4g} MWh_ex)"
            )
    bd = res["blind_decision"]
    pi = res["perfect_information"]
    lines.append(
        f"Screened without new evidence: {bd['recommended_option_id']!r} "
        f"(net={float(bd['expected_net_currency']):+,.2f} {cur}, "
        f"downside={float(bd['downside_net_currency']):+,.2f} {cur}) | "
        f"EVPI = {float(pi['evpi_currency']):,.2f} {cur}"
    )
    if res.get("disqualified_options"):
        lines.append("Disqualified right now (guardrail cannot be traded off for cash):")
        for d in res["disqualified_options"]:
            lines.append(f"  [BLOCKED] {d['option_id']!r}: {'; '.join(d['reasons'])}")
    return [res["decision_record"]["display"], "", *lines] if "decision_record" in res else lines


def format_decision_portfolio(res: Mapping[str, Any]) -> List[str]:
    """Render a multi-project capital allocation plan as plain-English lines."""
    cur = str(res["currency"])
    tot = res["totals"]
    b_s = (
        f"{float(res['budget_currency']):,.2f} {cur}"
        if res.get("budget_currency") is not None
        else "unconstrained"
    )
    lines = [
        f"Decision Portfolio Capital Allocation (budget = {b_s}, basis = {res['capital_basis']})",
        f"Allocated: {float(res['capital_allocated_currency']):,.2f} {cur} -> "
        f"expected net = {float(tot['expected_net_currency']):+,.2f} {cur}, "
        f"avoided = {float(tot['expected_exergy_avoided_mwh_ex']):.4g} MWh_ex "
        f"({float(tot['expected_entropy_avoided_mj_per_k']):.4g} MJ/K)",
        "Screened funding selections:",
    ]
    for i, item in enumerate(res.get("funded_decisions") or (), start=1):
        target = item["option_id"] if item["mode"] == "act_now" else f"check:{item['check_id']}"
        lines.append(
            f"  {i}. {item['case_id']!r} [{item['mode']}] -> {target!r}: "
            f"capital={float(item['capital_allocated_currency']):,.2f} {cur}, "
            f"net={float(item['expected_net_currency']):+,.2f} {cur}, "
            f"avoided={float(item['expected_exergy_avoided_mwh_ex']):.4g} MWh_ex"
        )
    opt = res.get("portfolio_optimum")
    voc = res.get("value_of_computation")
    if isinstance(opt, Mapping) and isinstance(voc, Mapping):
        cert = "certified optimal" if opt.get("certified_optimal") else "bounded"
        lines.append(
            f"Optimizer ({opt['optimizer']}, {cert}, nodes={opt['bnb_nodes_explored']}): "
            f"gain vs top-1 greedy = {float(voc['voc_currency']):+,.2f} {cur} "
            f"({float(voc['voc_avoided_exergy_mwh_ex']):+.4g} MWh_ex)"
        )
    if res.get("quarantined_guardrail_blocked"):
        lines.append("Quarantined (guardrail blocked):")
        for q in res["quarantined_guardrail_blocked"]:
            lines.append(f"  [BLOCKED] {q['case_id']!r}")
    return [res["decision_record"]["display"], "", *lines] if "decision_record" in res else lines
