"""Resource-Bounded Identifiability (RBI) ladder auditing over integer compute budgets."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .channels import CompiledChannel
from .model import ValidationError

_EPS = 1e-12


def eval_claim_channel(
    compiled: CompiledChannel,
    prior: Mapping[str, float],
    values: Mapping[str, float],
    threshold: float,
    relation: str,
    world_breach_flags: Mapping[str, bool],
    max_breach_prob: float,
) -> Dict[str, Any]:
    """Evaluate claim status, intervals, admissibility, and EVSI for one compiled channel."""
    all_count = len(prior)
    by_signal: List[Dict[str, Any]] = []
    evsi = 0.0
    statuses: List[str] = []
    all_permitted = True

    for sig, p_sig, post in compiled.signal_law_and_posteriors(prior):
        support = sorted(w for w, p in post.items() if p > 0.0)
        vals = [values[w] for w in support]
        lo, hi = min(vals), max(vals)
        p_breach = math.fsum(p for w, p in post.items() if world_breach_flags.get(w, False))
        permitted = p_breach <= max_breach_prob + _EPS
        if not permitted:
            all_permitted = False

        if relation == "at_least":
            if lo >= threshold:
                st = "supported"
            elif hi < threshold:
                st = "not_supported"
            else:
                st = "unidentified" if len(support) >= all_count else "inconclusive"
        else:
            if hi <= threshold:
                st = "supported"
            elif lo > threshold:
                st = "not_supported"
            else:
                st = "unidentified" if len(support) >= all_count else "inconclusive"
        statuses.append(st)

        # Decision payoff relative to threshold: positive margin when permitted and claim holds.
        exp_val = math.fsum(p * values[w] for w, p in post.items())
        margin = (exp_val - threshold) if relation == "at_least" else (threshold - exp_val)
        if permitted and margin > 0.0:
            evsi += p_sig * margin

        by_signal.append(
            {
                "signal": sig,
                "probability": round(p_sig, 12),
                "possible_worlds": support,
                "identified_interval": [round(lo, 12), round(hi, 12)],
                "claim_status": st,
                "posterior_breach_probability": round(p_breach, 12),
                "limit_permitted": permitted,
            }
        )

    unique = set(statuses)
    agg = next(
        (u for u in ("supported", "not_supported", "unidentified") if unique == {u}),
        "inconclusive",
    )
    all_vals = [values[w] for w in prior if prior[w] > 0.0]
    evpi = math.fsum(
        p
        * (
            max(0.0, (values[w] - threshold) if relation == "at_least" else (threshold - values[w]))
            if not world_breach_flags.get(w, False)
            else 0.0
        )
        for w, p in prior.items()
    )
    return {
        "channel_id": compiled.channel.id,
        "status": agg,
        "identified_interval": [round(min(all_vals), 12), round(max(all_vals), 12)],
        "go_permitted": agg == "supported" and all_permitted,
        "evpi": round(evpi, 12),
        "evsi": round(evsi, 12),
        "by_signal": by_signal,
    }


def audit_rbi_ladder(
    compiled_rungs: Sequence[CompiledChannel],
    prior: Mapping[str, float],
    values: Mapping[str, float],
    threshold: float,
    relation: str,
    world_breach_flags: Mapping[str, bool],
    max_breach_prob: float,
    authorized_budget_units: int,
) -> Dict[str, Any]:
    """Audit identifiability and EVSI monotonicity along an integer compute-budget ladder."""
    if isinstance(authorized_budget_units, bool) or not isinstance(authorized_budget_units, int):
        raise ValidationError("authorized_budget_units must be an integer")
    if authorized_budget_units < 0:
        raise ValidationError("authorized_budget_units must be >= 0")

    ordered = sorted(compiled_rungs, key=lambda c: int(c.channel.budget_units or 0))
    seen_budgets = set()
    ladder: List[Dict[str, Any]] = []
    prev_evsi = -1.0
    monotone_ok = True
    b_star: Optional[int] = None
    active_row: Optional[Dict[str, Any]] = None

    for comp in ordered:
        bu = int(comp.channel.budget_units or 0)
        if bu in seen_budgets:
            raise ValidationError(f"duplicate budget_units {bu} in compute ladder")
        seen_budgets.add(bu)
        res = eval_claim_channel(
            comp, prior, values, threshold, relation, world_breach_flags, max_breach_prob
        )
        if res["evsi"] + 1e-9 < prev_evsi:
            monotone_ok = False
        prev_evsi = res["evsi"]

        identified = all(
            row["claim_status"] in ("supported", "not_supported") for row in res["by_signal"]
        )
        if identified and b_star is None:
            b_star = bu
        cost_amt = comp.channel.cost.amount
        row = {
            "budget_units": bu,
            "channel_id": comp.channel.id,
            "status": res["status"],
            "identified": identified,
            "evsi": res["evsi"],
            "computational_gap": round(max(0.0, res["evpi"] - res["evsi"]), 12),
            "cost_amount": cost_amt,
            "cost_currency": comp.channel.cost.currency,
            "net_voc": round(res["evsi"] - cost_amt, 12),
            "resources": [r.to_dict() for r in comp.channel.cost.resources],
        }
        ladder.append(row)
        if bu <= authorized_budget_units:
            active_row = row

    admissible = bool(active_row is not None and active_row["identified"])
    return {
        "authorized_budget_units": authorized_budget_units,
        "active_budget_units": None if active_row is None else active_row["budget_units"],
        "active_channel_id": None if active_row is None else active_row["channel_id"],
        "minimum_identifying_budget_b_star": b_star,
        "admissible_under_budget": admissible,
        "computational_gap": None if active_row is None else active_row["computational_gap"],
        "active_net_voc": None if active_row is None else active_row["net_voc"],
        "active_resources": [] if active_row is None else active_row["resources"],
        "monotone_evsi_verified": monotone_ok,
        "ladder": ladder,
    }
