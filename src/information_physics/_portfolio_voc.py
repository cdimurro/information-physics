"""Heuristics, local search, and Value of Computation (VoC) decomposition for MCKP."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ._portfolio_opt import KnapsackOption, prune_dominated_options, run_bnb

_EPS = 1e-12


def _greedy_top1(
    raw_classes: Sequence[Sequence[KnapsackOption]],
    budget: Optional[float],
    max_deployments: Optional[int],
) -> Tuple[List[KnapsackOption], float]:
    """Baseline V0: pick each asset's top net-VoI sensor, then density-greedy."""
    tops = [
        max(cls, key=lambda o: (o.net_voi, -o.cost, o.channel_id)) for cls in raw_classes if cls
    ]
    tops.sort(
        key=lambda o: (
            -(float("inf") if o.cost <= _EPS else o.net_voi / o.cost),
            -o.net_voi,
            o.case_id,
        )
    )
    chosen: List[KnapsackOption] = []
    rem = budget
    for opt in tops:
        if max_deployments is not None and len(chosen) >= max_deployments:
            break
        if rem is None or opt.cost <= rem + _EPS:
            chosen.append(opt)
            if rem is not None:
                rem = max(0.0, rem - opt.cost)
    return chosen, math.fsum(o.net_voi for o in chosen)


def _greedy_multichoice(
    classes: Sequence[Sequence[KnapsackOption]],
    budget: Optional[float],
    max_deployments: Optional[int],
) -> Tuple[List[Optional[KnapsackOption]], float]:
    """Incremental-slope greedy heuristic V2 over all pruned options."""
    choice: List[Optional[KnapsackOption]] = [None] * len(classes)
    rem = float("inf") if budget is None else budget
    used_slots = 0
    while True:
        best_step: Optional[Tuple[float, float, int, KnapsackOption, float]] = None
        for idx, cls in enumerate(classes):
            cur = choice[idx]
            cur_c = 0.0 if cur is None else cur.cost
            cur_v = 0.0 if cur is None else cur.net_voi
            if cur is None and max_deployments is not None and used_slots >= max_deployments:
                continue
            for opt in cls:
                dc = opt.cost - cur_c
                dv = opt.net_voi - cur_v
                if dv <= _EPS or dc > rem + _EPS:
                    continue
                slope = float("inf") if dc <= _EPS else dv / dc
                cand = (slope, dv, -idx, opt, dc)
                if best_step is None or cand[:3] > best_step[:3]:
                    best_step = cand
        if best_step is None:
            break
        _, _, neg_idx, opt, dc = best_step
        idx = -neg_idx
        if choice[idx] is None:
            used_slots += 1
        choice[idx] = opt
        if budget is not None:
            rem = max(0.0, rem - dc)
    return choice, math.fsum(o.net_voi for o in choice if o is not None)


def _local_improve(
    classes: Sequence[Sequence[KnapsackOption]],
    start_choice: Sequence[Optional[KnapsackOption]],
    budget: Optional[float],
    max_deployments: Optional[int],
) -> Tuple[List[Optional[KnapsackOption]], float]:
    """Deterministic 1-opt / 2-asset swap polish on a feasible incumbent."""
    choice = list(start_choice)
    cur_cost = math.fsum(o.cost for o in choice if o is not None)
    cur_val = math.fsum(o.net_voi for o in choice if o is not None)
    used = sum(1 for o in choice if o is not None)
    cap = float("inf") if budget is None else budget
    improved = True
    while improved:
        improved = False
        for i, cls in enumerate(classes):
            old = choice[i]
            oc = 0.0 if old is None else old.cost
            ov = 0.0 if old is None else old.net_voi
            for opt in cls:
                if opt is old:
                    continue
                if old is None and max_deployments is not None and used >= max_deployments:
                    continue
                nc = cur_cost - oc + opt.cost
                nv = cur_val - ov + opt.net_voi
                if nc <= cap + _EPS and nv > cur_val + _EPS:
                    choice[i] = opt
                    if old is None:
                        used += 1
                    cur_cost, cur_val = nc, nv
                    improved = True
                    break
        if improved:
            continue
        n = len(classes)
        for i in range(n):
            oi = choice[i]
            if oi is None:
                continue
            for j in range(n):
                if i == j:
                    continue
                oj = choice[j]
                base_c = cur_cost - oi.cost - (0.0 if oj is None else oj.cost)
                base_v = cur_val - oi.net_voi - (0.0 if oj is None else oj.net_voi)
                for opt_j in classes[j]:
                    if opt_j is oj:
                        continue
                    nc = base_c + opt_j.cost
                    nv = base_v + opt_j.net_voi
                    if nc <= cap + _EPS and nv > cur_val + _EPS:
                        choice[i] = None
                        choice[j] = opt_j
                        if oj is not None:
                            used -= 1
                        cur_cost, cur_val = nc, nv
                        improved = True
                        break
                if improved:
                    break
            if improved:
                break
    return choice, cur_val


def _class_sort_key(cls: Sequence[KnapsackOption]) -> Tuple[float, float, str]:
    best_slope = max((float("inf") if o.cost <= _EPS else o.net_voi / o.cost) for o in cls)
    return (-best_slope, -cls[-1].net_voi, cls[0].case_id)


def solve_measurement_mckp(
    raw_classes: Sequence[Sequence[KnapsackOption]],
    *,
    budget_currency: Optional[float],
    max_deployments: Optional[int] = None,
    work_budget_units: int = 50_000,
    optimizer: str = "exact_mckp",
) -> Dict[str, Any]:
    """Solve MCKP over all admissible options and compute the Value of Computation."""
    if optimizer not in ("exact_mckp", "greedy_top1"):
        raise ValueError(f"optimizer must be 'exact_mckp' or 'greedy_top1', got {optimizer!r}")
    if max_deployments is not None and (
        isinstance(max_deployments, bool)
        or not isinstance(max_deployments, int)
        or max_deployments < 0
    ):
        raise ValueError(f"max_deployments must be a non-negative int, got {max_deployments!r}")
    if (
        isinstance(work_budget_units, bool)
        or not isinstance(work_budget_units, int)
        or work_budget_units < 1
    ):
        raise ValueError(f"work_budget_units must be an int >= 1, got {work_budget_units!r}")

    v0_chosen, v0_val = _greedy_top1(raw_classes, budget_currency, max_deployments)

    pruned_classes: List[List[KnapsackOption]] = []
    pruned_count = 0
    for cls in raw_classes:
        kept, dropped = prune_dominated_options(cls, budget_currency)
        pruned_count += dropped
        if kept:
            pruned_classes.append(kept)
    pruned_classes.sort(key=_class_sort_key)

    v2_choice, v2_val = _greedy_multichoice(pruned_classes, budget_currency, max_deployments)
    warm_choice, warm_val = _local_improve(
        pruned_classes, v2_choice, budget_currency, max_deployments
    )

    top1_classes = [
        [max(cls, key=lambda o: (o.net_voi, -o.cost, o.channel_id))] for cls in pruned_classes
    ]
    t1_warm, t1_wval = _greedy_multichoice(top1_classes, budget_currency, max_deployments)
    _, v1_val, _, _, _, _ = run_bnb(
        top1_classes,
        budget_currency,
        max_deployments,
        min(work_budget_units, 10_000),
        t1_warm,
        t1_wval,
    )

    v3_chosen, v3_val, cert_ub, root_ub, certified, nodes = run_bnb(
        pruned_classes, budget_currency, max_deployments, work_budget_units, warm_choice, warm_val
    )
    if v0_val > v3_val + _EPS:
        v3_chosen, v3_val = list(v0_chosen), v0_val
        cert_ub = max(cert_ub, v3_val)

    active = v0_chosen if optimizer == "greedy_top1" else v3_chosen
    active.sort(key=lambda o: (-o.net_voi, o.cost, o.case_id))

    v0_mwh = math.fsum(o.avoided_exergy_mwh_ex for o in v0_chosen)
    v3_mwh = math.fsum(o.avoided_exergy_mwh_ex for o in v3_chosen)
    voc_currency = max(0.0, v3_val - v0_val)
    voc_rel = (voc_currency / v0_val) if v0_val > _EPS else (None if voc_currency <= _EPS else 1.0)
    eff_v1 = max(v0_val, v1_val)

    return {
        "selected": active,
        "portfolio_optimum": {
            "optimizer": optimizer,
            "problem_class": "multiple_choice_knapsack",
            "max_deployments": max_deployments,
            "certified_optimal": certified if optimizer == "exact_mckp" else False,
            "optimal_net_voi_currency": v3_val,
            "upper_bound_currency": cert_ub,
            "upper_bound_gap_currency": max(0.0, cert_ub - v3_val),
            "root_lp_integrality_gap_currency": max(0.0, root_ub - v3_val),
            "dominated_options_pruned": pruned_count,
            "bnb_nodes_explored": nodes,
            "work_budget_units": work_budget_units,
        },
        "value_of_computation": {
            "baseline_greedy_top1_net_voi_currency": v0_val,
            "exact_top1_net_voi_currency": eff_v1,
            "multichoice_greedy_net_voi_currency": v2_val,
            "exact_mckp_net_voi_currency": v3_val,
            "voc_currency": voc_currency,
            "voc_relative": voc_rel,
            "voc_avoided_exergy_mwh_ex": v3_mwh - v0_mwh,
            "decomposition": {
                "ordering_gain_currency": max(0.0, eff_v1 - v0_val),
                "multi_choice_option_gain_currency": max(0.0, v3_val - eff_v1),
                "exactness_over_multichoice_greedy_currency": max(0.0, v3_val - v2_val),
            },
        },
    }
