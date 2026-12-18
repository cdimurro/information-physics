"""Multi-period phased capex allocation over exact MCKP while preserving guardrail quarantine."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

from ._decision_portfolio import allocate_decision_portfolio
from .accounts import account_portfolio_summary
from .decision_policy import DecisionError, DecisionPolicyResult


def allocate_phased_decision_portfolio(
    projects: Sequence[DecisionPolicyResult],
    periods: Sequence[Mapping[str, Any]],
    *,
    capital_basis: str = "expected",
    work_budget_units: int = 50_000,
    optimizer: str = "exact_mckp",
    discount_rate: float = 0.0,
) -> Dict[str, Any]:
    """Allocate competing capital projects across sequential budget periods via exact MCKP.

    Preserves non-compensatory guardrail quarantine across every period, tracks
    undiscounted physical exergy/entropy separately from discounted financial NPV,
    and optionally rolls unused budget forward when ``rollover_unused=True``.
    """
    if not projects:
        raise DecisionError("at least one decision project is required")
    if not periods:
        raise DecisionError("at least one budget period is required")
    if not math.isfinite(discount_rate) or discount_rate < 0.0:
        raise DecisionError(f"discount_rate must be finite and >= 0, got {discount_rate!r}")
    currencies = {p.currency for p in projects}
    if len(currencies) > 1:
        raise DecisionError(f"portfolio projects must share one currency, got {sorted(currencies)}")
    currency = next(iter(currencies))

    remaining = list(projects)
    carryover = 0.0
    period_allocations: List[Dict[str, Any]] = []
    funded_all: List[Dict[str, Any]] = []
    all_accounts: List[Any] = []
    quarantined_by_id: Dict[str, Dict[str, Any]] = {}
    total_allocated = 0.0
    total_budget_supplied = 0.0
    total_net = 0.0
    total_discounted_net = 0.0
    total_exergy = 0.0
    total_entropy = 0.0

    for idx, p_spec in enumerate(periods):
        pid = str(p_spec.get("id") or f"period_{idx + 1}")
        raw_budget = p_spec.get("budget_currency")
        if raw_budget is not None:
            b_val = float(raw_budget)
            if not math.isfinite(b_val) or b_val < 0.0:
                raise DecisionError(f"period {pid!r}: budget_currency must be >= 0")
            effective_budget: Optional[float] = b_val + carryover
            total_budget_supplied += b_val
        else:
            effective_budget = None
        max_proj = p_spec.get("max_projects")
        max_proj_int = None if max_proj is None else int(max_proj)
        df = (
            float(p_spec["discount_factor"])
            if "discount_factor" in p_spec and p_spec["discount_factor"] is not None
            else (1.0 / ((1.0 + discount_rate) ** idx))
        )
        if not math.isfinite(df) or df <= 0.0:
            raise DecisionError(f"period {pid!r}: discount_factor must be > 0")
        rollover = bool(p_spec.get("rollover_unused", False))
        allowed_ids = (
            {str(x) for x in p_spec["eligible_case_ids"]}
            if p_spec.get("eligible_case_ids") is not None
            else None
        )

        pool = [p for p in remaining if allowed_ids is None or p.case_id in allowed_ids]
        if not pool:
            period_allocations.append(
                {
                    "period_id": pid,
                    "effective_budget_currency": effective_budget,
                    "capital_allocated_currency": 0.0,
                    "unused_budget_currency": effective_budget,
                    "discount_factor": round(df, 6),
                    "funded_decisions": [],
                }
            )
            carryover = (
                (effective_budget or 0.0) if rollover and effective_budget is not None else 0.0
            )
            continue

        step = allocate_decision_portfolio(
            pool,
            budget_currency=effective_budget,
            max_projects=max_proj_int,
            capital_basis=capital_basis,
            work_budget_units=work_budget_units,
            optimizer=optimizer,
        )
        for q in step["quarantined_guardrail_blocked"]:
            quarantined_by_id[q["case_id"]] = q

        funded_ids = set()
        step_funded: List[Dict[str, Any]] = []
        for item in step["funded_decisions"]:
            tagged = {**item, "period_id": pid, "discount_factor": round(df, 6)}
            step_funded.append(tagged)
            funded_all.append(tagged)
            funded_ids.add(item["case_id"])
            total_discounted_net += float(item["expected_net_currency"]) * df

        step_alloc = float(step["capital_allocated_currency"])
        step_unused = None if effective_budget is None else max(0.0, effective_budget - step_alloc)
        carryover = step_unused if (rollover and step_unused is not None) else 0.0

        total_allocated += step_alloc
        total_net += float(step["totals"]["expected_net_currency"])
        total_exergy += float(step["totals"]["expected_exergy_avoided_mwh_ex"])
        total_entropy += float(step["totals"]["expected_entropy_avoided_mj_per_k"])
        all_accounts.extend(step.get("accounts", ()))

        period_allocations.append(
            {
                "period_id": pid,
                "effective_budget_currency": effective_budget,
                "capital_allocated_currency": step_alloc,
                "unused_budget_currency": step_unused,
                "discount_factor": round(df, 6),
                "funded_decisions": step_funded,
                "portfolio_optimum": step["portfolio_optimum"],
            }
        )
        remaining = [
            p
            for p in remaining
            if p.case_id not in funded_ids and p.case_id not in quarantined_by_id
        ]

    unfunded = [{"case_id": p.case_id, "title": p.title, "verdict": p.verdict} for p in remaining]
    return {
        "currency": currency,
        "capital_basis": capital_basis,
        "budget_currency": total_budget_supplied
        if any(p.get("budget_currency") is not None for p in periods)
        else None,
        "capital_allocated_currency": round(total_allocated, 6),
        "remaining_budget_currency": (
            round(max(0.0, total_budget_supplied - total_allocated), 6)
            if any(p.get("budget_currency") is not None for p in periods)
            else None
        ),
        "period_count": len(periods),
        "period_allocations": period_allocations,
        "funded_decisions": funded_all,
        "deferred_unfunded": unfunded,
        "quarantined_guardrail_blocked": list(quarantined_by_id.values()),
        "portfolio_optimum": {
            "method": f"phased_{optimizer}",
            "periods": len(periods),
            "funded_count": len(funded_all),
            "deferred_count": len(unfunded),
        },
        "totals": {
            "expected_net_currency": round(total_net, 6),
            "discounted_expected_net_currency": round(total_discounted_net, 6),
            "expected_exergy_avoided_mwh_ex": round(total_exergy, 6),
            "expected_entropy_avoided_mj_per_k": round(total_entropy, 6),
        },
        "accounts": all_accounts,
        "account_summary": account_portfolio_summary([])
        if not all_accounts
        else {"account_count": len(all_accounts)},
    }
