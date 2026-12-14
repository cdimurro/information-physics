"""Exact Multiple-Choice Knapsack (MCKP) core: dominance pruning, LP bound, and B&B.

Each asset class offers zero or more positive-net-VoI measurement options (at most
one deployed per asset) under a currency budget and optional cardinality cap
(``max_deployments``, Bienstock 1996). Pure Python stdlib, 100% deterministic.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_EPS = 1e-12


@dataclass(frozen=True)
class KnapsackOption:
    """One admissible positive-net-VoI measurement option for a single asset."""

    case_idx: int
    case_id: str
    title: str
    channel_id: str
    cost: float
    gross_savings: float
    net_voi: float
    avoided_exergy_mwh_ex: float
    avoided_entropy_mj_per_k: float
    roi_multiple: Optional[float]
    payback_periods: Optional[float]

    def to_row(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "title": self.title,
            "channel_id": self.channel_id,
            "measurement_cost_currency": self.cost,
            "gross_savings_currency": self.gross_savings,
            "net_voi_currency": self.net_voi,
            "roi_multiple": self.roi_multiple,
            "payback_periods": self.payback_periods,
            "avoided_exergy_mwh_ex": self.avoided_exergy_mwh_ex,
            "avoided_entropy_mj_per_k": self.avoided_entropy_mj_per_k,
        }


def option_from_measurement_item(
    idx: int, case_id: str, title: str, item: Mapping[str, Any]
) -> KnapsackOption:
    """Build a KnapsackOption from a ranked measurement dict."""
    return KnapsackOption(
        case_idx=idx,
        case_id=case_id,
        title=title,
        channel_id=str(item["channel_id"]),
        cost=float(item["measurement_cost_currency"]),
        gross_savings=float(item["gross_savings_currency"]),
        net_voi=float(item["net_voi_currency"]),
        avoided_exergy_mwh_ex=float(item["incremental_evsi_mwh_ex"]),
        avoided_entropy_mj_per_k=float(item["incremental_entropy_avoided_mj_per_k"]),
        roi_multiple=item["roi_multiple"],
        payback_periods=item["payback_periods"],
    )


def prune_dominated_options(
    options: Sequence[KnapsackOption],
    budget: Optional[float],
) -> Tuple[List[KnapsackOption], int]:
    """Remove options dominated within their asset class (exact MCKP reduction).

    An option ``b`` is dominated by ``a`` (or by do-nothing ``(0, 0)``) when
    ``a.cost <= b.cost`` and ``a.net_voi >= b.net_voi``. Surviving options have
    strictly increasing cost and strictly increasing positive net VoI.
    """
    feasible = [
        opt
        for opt in options
        if opt.net_voi > _EPS and (budget is None or opt.cost <= budget + _EPS)
    ]
    feasible.sort(key=lambda o: (o.cost, -o.net_voi, o.channel_id))
    kept: List[KnapsackOption] = []
    best_val = 0.0
    for opt in feasible:
        if opt.net_voi > best_val + _EPS:
            if kept and opt.cost <= kept[-1].cost + _EPS:
                kept[-1] = opt
            else:
                kept.append(opt)
            best_val = opt.net_voi
    return kept, len(options) - len(kept)


def lp_hull_segments(options: Sequence[KnapsackOption]) -> List[Tuple[float, float, float]]:
    """Build upper concave hull incremental segments ``(slope, dc, dv)`` for one class."""
    hull: List[Tuple[float, float]] = [(0.0, 0.0)]
    for opt in options:
        pt = (opt.cost, opt.net_voi)
        while len(hull) >= 2:
            c0, v0 = hull[-2]
            c1, v1 = hull[-1]
            c2, v2 = pt
            # Drop middle point when slope(0->1) <= slope(1->2) (non-concave).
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
    classes: Sequence[Sequence[KnapsackOption]],
    hulls: Sequence[Sequence[Tuple[float, float, float]]],
    start: int,
    rem_budget: Optional[float],
    rem_slots: Optional[int],
) -> float:
    """Valid LP + cardinality upper bound for remaining classes ``classes[start:]``."""
    if start >= len(classes) or (rem_slots is not None and rem_slots <= 0):
        return 0.0
    if rem_budget is None:
        vals = [cls[-1].net_voi for cls in classes[start:] if cls]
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
                    best_i = opt.net_voi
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


def run_bnb(
    classes: Sequence[Sequence[KnapsackOption]],
    budget: Optional[float],
    max_deployments: Optional[int],
    work_budget_units: int,
    warm_choice: Sequence[Optional[KnapsackOption]],
    warm_val: float,
) -> Tuple[List[KnapsackOption], float, float, float, bool, int]:
    """Exact deterministic DFS Branch-and-Bound for MCKP with optional cardinality cap."""
    n = len(classes)
    if n == 0 or (max_deployments is not None and max_deployments <= 0):
        return [], 0.0, 0.0, 0.0, True, 0
    if budget is None:
        best_per = [cls[-1] for cls in classes]
        best_per.sort(key=lambda o: (-o.net_voi, o.cost, o.case_id))
        chosen = best_per[:max_deployments] if max_deployments is not None else best_per
        val = math.fsum(o.net_voi for o in chosen)
        return chosen, val, val, val, True, 0

    hulls = [lp_hull_segments(cls) for cls in classes]
    root_ub = upper_bound(classes, hulls, 0, budget, max_deployments)
    best_choice = list(warm_choice)
    best_val = warm_val

    if root_ub <= best_val + _EPS:
        chosen = [o for o in best_choice if o is not None]
        return chosen, best_val, best_val, root_ub, True, 0

    nodes = 0
    budget_hit = False
    open_max_ub = best_val
    cur_choice: List[Optional[KnapsackOption]] = [None] * n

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
                    cur_v + opt.net_voi,
                )
        cur_choice[idx] = None
        dfs(idx + 1, rem_b, rem_k, cur_v)

    dfs(0, budget, max_deployments, 0.0)
    chosen = [o for o in best_choice if o is not None]
    cert_ub = best_val if not budget_hit else max(best_val, open_max_ub)
    return chosen, best_val, cert_ub, root_ub, (not budget_hit), nodes
