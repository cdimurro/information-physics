"""Exact v1.1 channel cost ceilings, minimax regret, and value_if_passed counterfactuals."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from .model_case import Case

_EPS = 1e-12


def compute_channel_cost_ceilings(
    channel_evals: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """Compute exact break-even cost ceiling for each admissible candidate channel."""
    rows: List[Dict[str, Any]] = []
    for ev in channel_evals:
        if not ev.get("admissible"):
            continue
        cost = float(ev["cost_amount"])
        gain_lo = float(ev["net_gain_over_blind_low"])
        gain_hi = float(ev["net_gain_over_blind_high"])
        rows.append(
            {
                "channel_id": ev["channel_id"],
                "current_cost": round(cost, 12),
                "max_viable_cost_low": round(max(0.0, cost + gain_lo), 12),
                "max_viable_cost_high": round(max(0.0, cost + gain_hi), 12),
                "margin_over_blind_low": round(gain_lo, 12),
                "margin_over_blind_high": round(gain_hi, 12),
            }
        )
    return rows


def compute_minimax_regret(
    *,
    best_by_world_net_high: Mapping[str, float],
    blind_world_net_low: Optional[Mapping[str, float]],
    channel_world_net_low: Optional[Mapping[str, float]],
) -> Dict[str, Optional[float]]:
    """Worst-case regret of acting blind vs. upgrading the recommended channel."""
    blind_reg: Optional[float] = None
    if blind_world_net_low is not None:
        blind_reg = round(
            max(
                (
                    max(0.0, best_by_world_net_high[w] - blind_world_net_low[w])
                    for w in best_by_world_net_high
                ),
                default=0.0,
            ),
            12,
        )
    chan_reg: Optional[float] = None
    if channel_world_net_low is not None:
        chan_reg = round(
            max(
                (
                    max(0.0, best_by_world_net_high[w] - channel_world_net_low[w])
                    for w in best_by_world_net_high
                ),
                default=0.0,
            ),
            12,
        )
    return {
        "blind_max_regret": blind_reg,
        "recommended_channel_max_regret": chan_reg,
    }


def compute_value_if_passed(
    case: Case,
    base_net_low: float,
    eff_case_limits: Mapping[str, str],
    eval_fn: Callable[[Mapping[str, str]], Dict[str, Any]],
) -> Dict[str, Any]:
    """Counterfactual incremental value assuming unverified case limits pass.

    Computes both single-limit flips AND the joint ``all_unverified_passed``
    counterfactual (avoiding zero-delta artifacts when two limits are unverified).
    """
    unverified = sorted(k for k, v in eff_case_limits.items() if v == "unverified")
    if not unverified:
        return {
            "counterfactual_assumes_pass": True,
            "unverified_case_limits": [],
            "single_limit": [],
            "all_unverified_passed": None,
        }

    single: List[Dict[str, Any]] = []
    for lname in unverified:
        hyp = dict(eff_case_limits)
        hyp[lname] = "pass"
        hres = eval_fn(hyp)
        h_net = float(hres["expected_net_low"])
        single.append(
            {
                "limit": lname,
                "counterfactual_verdict": hres["verdict"],
                "delta_expected_net_currency": round(h_net - base_net_low, 12),
            }
        )

    all_pass = {k: ("pass" if v == "unverified" else v) for k, v in eff_case_limits.items()}
    joint_res = eval_fn(all_pass)
    joint_net = float(joint_res["expected_net_low"])
    return {
        "counterfactual_assumes_pass": True,
        "unverified_case_limits": unverified,
        "single_limit": single,
        "all_unverified_passed": {
            "limits": unverified,
            "counterfactual_verdict": joint_res["verdict"],
            "delta_expected_net_currency": round(joint_net - base_net_low, 12),
        },
    }
