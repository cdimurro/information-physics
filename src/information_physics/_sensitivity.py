"""Analytical break-even sensitivity thresholds for decision policies and measurement VoI."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

_EPS = 1e-12


def compute_decision_break_even(result: Mapping[str, Any]) -> Dict[str, Any]:
    """Compute exact closed-form break-even thresholds for a DecisionPolicyResult dict."""
    verdict = str(result.get("verdict", ""))
    blind = result.get("blind_decision") or {}
    pi = result.get("perfect_information") or {}
    options = list(result.get("option_evaluations") or ())
    checks = list(result.get("check_evaluations") or ())

    admissible_opts = [o for o in options if o.get("admissible_now")]
    best_opt = (
        max(admissible_opts, key=lambda o: float(o.get("expected_net_currency", 0.0)))
        if admissible_opts
        else None
    )
    act_now_headroom: Optional[float] = (
        round(float(best_opt["expected_net_currency"]), 6) if best_opt is not None else None
    )

    check_ceilings: List[Dict[str, Any]] = []
    for chk in checks:
        if not chk.get("all_signals_admissible"):
            continue
        cost = float(chk.get("check_cost_currency", 0.0))
        gain = float(chk.get("net_gain_over_act_now_currency", 0.0))
        check_ceilings.append(
            {
                "channel_id": chk["channel_id"],
                "current_check_cost_currency": round(cost, 6),
                "max_viable_check_cost_currency": round(max(0.0, cost + gain), 6),
                "margin_over_act_now_currency": round(gain, 6),
            }
        )

    evpi = float(pi.get("evpi_currency", 0.0))
    recommended_check_ceiling: Optional[float] = None
    rec_cid = result.get("recommended_check_id")
    if rec_cid is not None:
        for row in check_ceilings:
            if row["channel_id"] == rec_cid:
                recommended_check_ceiling = row["max_viable_check_cost_currency"]
                break

    return {
        "verdict": verdict,
        "blind_option_id": blind.get("option_id"),
        "act_now_capex_headroom_currency": act_now_headroom,
        "evpi_max_check_budget_currency": round(max(0.0, evpi), 6),
        "recommended_check_cost_ceiling_currency": recommended_check_ceiling,
        "check_cost_break_evens": check_ceilings,
    }


def compute_measurement_break_even(result: Mapping[str, Any]) -> Dict[str, Any]:
    """Compute exact break-even exergy price and sensor cost ceiling for each candidate."""
    price = float(result.get("exergy_price_per_mwh_ex", 0.0))
    ranked = list(result.get("ranked_measurements") or ())
    rows: List[Dict[str, Any]] = []
    for item in ranked:
        evsi_mwh = float(item.get("incremental_evsi_mwh_ex", 0.0))
        cost = float(item.get("measurement_cost_currency", 0.0))
        gross = float(item.get("gross_savings_currency", 0.0))
        be_price = (cost / evsi_mwh) if evsi_mwh > _EPS else None
        rows.append(
            {
                "channel_id": item["channel_id"],
                "break_even_exergy_price_per_mwh_ex": round(be_price, 6)
                if be_price is not None
                else None,
                "current_exergy_price_per_mwh_ex": round(price, 6),
                "price_margin_ratio": round(price / be_price, 4)
                if (be_price and be_price > _EPS)
                else None,
                "max_viable_sensor_cost_currency": round(max(0.0, gross), 6),
                "sensor_cost_headroom_currency": round(gross - cost, 6),
            }
        )
    return {
        "exergy_price_per_mwh_ex": round(price, 6),
        "candidate_break_evens": rows,
    }
