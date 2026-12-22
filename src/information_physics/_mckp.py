"""Exact Multiple-Choice Knapsack (MCKP) solver: dominance pruning, LP bound, and B&B.

Each case class offers zero or more positive-net-value commitment options (at most one
chosen per case) under a currency budget and optional cardinality cap (Bienstock 1996).
Supported by Lean 4 supporting lemmas (dominance_pruning_exact,
relaxation_certificate_exact, voc_nonnegative). Pure Python stdlib, deterministic.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

_EPS = 1e-12


@dataclass(frozen=True)
class PortfolioOption:
    """One admissible positive-net commitment option for a single case."""

    case_idx: int
    case_id: str
    title: str
    mode: str  # "commit_now" | "upgrade_channel"
    target_id: str
    cost: float
    expected_capital: float
    peak_capital: float
    net_value: float
    baseline_net: float
    detail: Dict[str, Any]


def prune_dominated_options(
    options: Sequence[PortfolioOption],
    budget: Optional[float],
) -> Tuple[List[PortfolioOption], int]:
    """Remove options dominated within their case class (exact MCKP reduction)."""
    feasible = [
        opt
        for opt in options
        if opt.net_value > _EPS and (budget is None or opt.cost <= budget + _EPS)
    ]
    feasible.sort(key=lambda o: (o.cost, -o.net_value, o.mode, o.target_id))
    kept: List[PortfolioOption] = []
    best_val = 0.0
    for opt in feasible:
        if opt.net_value > best_val + _EPS:
            if kept and opt.cost <= kept[-1].cost + _EPS:
                kept[-1] = opt
            else:
                kept.append(opt)
            best_val = opt.net_value
    return kept, len(options) - len(kept)


def lp_hull_segments(options: Sequence[PortfolioOption]) -> List[Tuple[float, float, float]]:
    """Build upper concave hull incremental segments (slope, dc, dv) for one class."""
    hull: List[Tuple[float, float]] = [(0.0, 0.0)]
    for opt in options:
        pt = (opt.cost, opt.net_value)
        while len(hull) >= 2:
            c0, v0 = hull[-2]
            c1, v1 = hull[-1]
            c2, v2 = pt
            if (v1 - v0) * (c2 - c1) <= (v2 - v1) * (c1 - c0) + _EPS:
                hull.pop()
            else:
                break
        hull.append(pt)
    segs: List[Tuple[float, float, float]] = []
    for i in range(1, len(hull)):
        dc = hull[i][0] - hull[i - 1][0]
        dv = hull[i][1] - hull[i - 1][1]
        if dv <= _EPS:
            continue
        slope = float("inf") if dc <= _EPS else dv / dc
        segs.append((slope, dc, dv))
    return segs


def upper_bound(
    classes: Sequence[Sequence[PortfolioOption]],
    hulls: Sequence[Sequence[Tuple[float, float, float]]],
    start: int,
    rem_budget: Optional[float],
    rem_slots: Optional[int],
) -> float:
    """Valid LP + cardinality upper bound for remaining classes[start:]."""
    if start >= len(classes) or (rem_slots is not None and rem_slots <= 0):
        return 0.0
    if rem_budget is None:
        vals = [cls[-1].net_value for cls in classes[start:] if cls]
        if rem_slots is not None and rem_slots < len(vals):
            vals.sort(reverse=True)
            return math.fsum(vals[:rem_slots])
        return math.fsum(vals)

    segs: List[Tuple[float, float, float]] = []
    card_vals: List[float] = []
    for i in range(start, len(classes)):
        cls = classes[i]
        if not cls or cls[0].cost > rem_budget + _EPS:
            continue
        segs.extend(hulls[i])
        if rem_slots is not None:
            best_i = 0.0
            for opt in cls:
                if opt.cost <= rem_budget + _EPS:
                    best_i = opt.net_value
                else:
                    break
            if best_i > _EPS:
                card_vals.append(best_i)

    segs.sort(key=lambda s: s[0], reverse=True)
    cap = rem_budget
    lp_val = 0.0
    for slope, dc, dv in segs:
        if dc <= _EPS:
            lp_val += dv
        elif dc <= cap + _EPS:
            lp_val += dv
            cap = max(0.0, cap - dc)
        else:
            lp_val += slope * cap
            break

    if rem_slots is not None and rem_slots < len(card_vals):
        card_vals.sort(reverse=True)
        return min(lp_val, math.fsum(card_vals[:rem_slots]))
    return lp_val


def greedy_baseline(
    classes: Sequence[Sequence[PortfolioOption]],
    budget: Optional[float],
    max_projects: Optional[int],
) -> Tuple[List[Optional[PortfolioOption]], float]:
    """Deterministic greedy value-per-dollar baseline for warm-start and VoC comparison."""
    n = len(classes)
    chosen: List[Optional[PortfolioOption]] = [None] * n
    if n == 0 or (max_projects is not None and max_projects <= 0):
        return chosen, 0.0
    # Candidate pool: highest value-per-cost option per class, plus top value option.
    ranked: List[Tuple[float, float, int, PortfolioOption]] = []
    for idx, cls in enumerate(classes):
        for opt in cls:
            ratio = float("inf") if opt.cost <= _EPS else (opt.net_value / opt.cost)
            ranked.append((ratio, opt.net_value, idx, opt))
    ranked.sort(key=lambda r: (-r[0], -r[1], r[3].case_id, r[3].target_id))

    rem_b = float("inf") if budget is None else budget
    used_slots = 0
    total_v = 0.0
    for _ratio, _val, idx, opt in ranked:
        if chosen[idx] is not None:
            continue
        if max_projects is not None and used_slots >= max_projects:
            break
        if opt.cost <= rem_b + _EPS:
            chosen[idx] = opt
            rem_b = max(0.0, rem_b - opt.cost)
            used_slots += 1
            total_v += opt.net_value
    return chosen, total_v


def solve_mckp(
    classes: Sequence[Sequence[PortfolioOption]],
    budget: Optional[float],
    max_projects: Optional[int],
    work_budget_units: int,
    optimizer: str = "exact_mckp",
) -> Dict[str, Any]:
    """Solve MCKP exactly via Branch-and-Bound (or greedy when requested)."""
    n = len(classes)
    warm_choice, greedy_val = greedy_baseline(classes, budget, max_projects)
    if optimizer == "greedy" or n == 0 or (max_projects is not None and max_projects <= 0):
        chosen = [o for o in warm_choice if o is not None]
        return {
            "chosen": chosen,
            "optimal_value": greedy_val,
            "certified_upper_bound": greedy_val,
            "root_upper_bound": greedy_val,
            "exact_optimum_certified": (optimizer != "greedy") or n == 0,
            "nodes_explored": 0,
            "greedy_value": greedy_val,
            "voc_currency": 0.0,
        }

    if budget is None:
        best_per = [cls[-1] for cls in classes]
        best_per.sort(key=lambda o: (-o.net_value, o.cost, o.case_id))
        chosen = best_per[:max_projects] if max_projects is not None else best_per
        val = math.fsum(o.net_value for o in chosen)
        return {
            "chosen": chosen,
            "optimal_value": val,
            "certified_upper_bound": val,
            "root_upper_bound": val,
            "exact_optimum_certified": True,
            "nodes_explored": 0,
            "greedy_value": greedy_val,
            "voc_currency": max(0.0, val - greedy_val),
        }

    hulls = [lp_hull_segments(cls) for cls in classes]
    root_ub = upper_bound(classes, hulls, 0, budget, max_projects)
    best_choice = list(warm_choice)
    best_val = greedy_val

    if root_ub <= best_val + _EPS:
        chosen = [o for o in best_choice if o is not None]
        return {
            "chosen": chosen,
            "optimal_value": best_val,
            "certified_upper_bound": best_val,
            "root_upper_bound": root_ub,
            "exact_optimum_certified": True,
            "nodes_explored": 0,
            "greedy_value": greedy_val,
            "voc_currency": max(0.0, best_val - greedy_val),
        }

    nodes = 0
    budget_hit = False
    open_max_ub = best_val
    cur_choice: List[Optional[PortfolioOption]] = [None] * n

    def dfs(idx: int, rem_b: float, rem_k: Optional[int], cur_v: float) -> None:
        nonlocal best_val, best_choice, nodes, budget_hit, open_max_ub
        if cur_v > best_val + _EPS:
            best_val = cur_v
            best_choice = list(cur_choice)
        if idx >= n or (rem_k is not None and rem_k <= 0):
            return
        ub = cur_v + upper_bound(classes, hulls, idx, rem_b, rem_k)
        if ub <= best_val + _EPS:
            return
        if nodes >= work_budget_units:
            budget_hit = True
            if ub > open_max_ub:
                open_max_ub = ub
            return
        nodes += 1
        for opt in reversed(classes[idx]):
            if opt.cost <= rem_b + _EPS:
                cur_choice[idx] = opt
                dfs(
                    idx + 1,
                    rem_b - opt.cost,
                    None if rem_k is None else rem_k - 1,
                    cur_v + opt.net_value,
                )
        cur_choice[idx] = None
        dfs(idx + 1, rem_b, rem_k, cur_v)

    dfs(0, budget, max_projects, 0.0)
    chosen = [o for o in best_choice if o is not None]
    cert_ub = best_val if not budget_hit else max(best_val, open_max_ub)
    return {
        "chosen": chosen,
        "optimal_value": best_val,
        "certified_upper_bound": cert_ub,
        "root_upper_bound": root_ub,
        "exact_optimum_certified": not budget_hit,
        "nodes_explored": nodes,
        "greedy_value": greedy_val,
        "voc_currency": max(0.0, best_val - greedy_val),
    }
