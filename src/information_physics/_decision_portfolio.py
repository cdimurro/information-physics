"""Exact multi-project capital allocation across competing actions and check-first plans.

Silently uses the Lean-verified exact Multiple-Choice Knapsack (MCKP) solver
underneath so each project can compete simultaneously with its admissible
``act_now`` tiers AND its admissible ``check_first`` contingency playbooks,
under a real capital budget and optional ``max_projects`` cardinality cap.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from ._portfolio_opt import KnapsackOption
from ._portfolio_voc import solve_measurement_mckp
from .accounts import RealValueAccount, account_portfolio_summary, build_real_value_account
from .decision_policy import DecisionError, DecisionPolicyResult

_EPS = 1e-12


def _project_candidates(
    idx: int,
    proj: DecisionPolicyResult,
    capital_basis: str,
) -> Tuple[List[KnapsackOption], Dict[str, Dict[str, Any]]]:
    opts: List[KnapsackOption] = []
    meta: Dict[str, Dict[str, Any]] = {}

    for item in proj.option_evaluations:
        net = float(item["expected_net_currency"])
        if not item["admissible_now"] or net <= _EPS:
            continue
        cost = float(item["upfront_cost_currency"])
        cid = f"act_now:{item['option_id']}"
        gross = net + cost
        opts.append(
            KnapsackOption(
                case_idx=idx,
                case_id=proj.case_id,
                title=proj.title,
                channel_id=cid,
                cost=cost,
                gross_savings=gross,
                net_voi=net,
                avoided_exergy_mwh_ex=float(item["expected_exergy_avoided_mwh_ex"]),
                avoided_entropy_mj_per_k=float(item["expected_entropy_avoided_mj_per_k"]),
                roi_multiple=(gross / cost) if cost > _EPS else None,
                payback_periods=(cost / gross) if gross > _EPS else None,
            )
        )
        meta[cid] = {
            "mode": "act_now",
            "option_id": item["option_id"],
            "option_label": item["label"],
            "check_id": None,
            "affected_party": item["affected_party"],
            "expected_capital_currency": cost,
            "peak_capital_currency": cost,
            "playbook": [],
        }

    for chk in proj.check_evaluations:
        net = float(chk["expected_net_after_check_cost_currency"])
        if not chk["all_signals_admissible"] or net <= _EPS:
            continue
        cost = float(
            chk["peak_capital_currency"]
            if capital_basis == "worst_case_peak"
            else chk["expected_capital_currency"]
        )
        cid = f"check_first:{chk['channel_id']}"
        gross = net + cost
        opts.append(
            KnapsackOption(
                case_idx=idx,
                case_id=proj.case_id,
                title=proj.title,
                channel_id=cid,
                cost=cost,
                gross_savings=gross,
                net_voi=net,
                avoided_exergy_mwh_ex=float(chk["expected_exergy_avoided_mwh_ex"]),
                avoided_entropy_mj_per_k=float(chk["expected_entropy_avoided_mj_per_k"]),
                roi_multiple=(gross / cost) if cost > _EPS else None,
                payback_periods=(cost / gross) if gross > _EPS else None,
            )
        )
        meta[cid] = {
            "mode": "check_first",
            "option_id": None,
            "option_label": None,
            "check_id": chk["channel_id"],
            "affected_party": proj.accounts[0].affected_party
            if proj.accounts
            else "decision_maker",
            "expected_capital_currency": float(chk["expected_capital_currency"]),
            "peak_capital_currency": float(chk["peak_capital_currency"]),
            "playbook": list(chk["playbook"]),
        }

    return opts, meta


def _account_for_funded(
    proj: DecisionPolicyResult, opt: KnapsackOption, info: Mapping[str, Any]
) -> RealValueAccount:
    return build_real_value_account(
        id=f"{proj.case_id}:{opt.channel_id}",
        label=f"{proj.title} ({opt.channel_id})",
        account_type="intervention_change",
        affected_party=str(info["affected_party"]),
        unit="MWh_ex",
        currency=proj.currency,
        fidelity_tier="F2",
        dimensions={
            "financial_cash_flow": opt.net_voi,
            "exergy_destruction_avoided_mwh_ex": opt.avoided_exergy_mwh_ex,
            "entropy_avoided_mj_per_k": opt.avoided_entropy_mj_per_k,
        },
        guardrails={"decision_guardrails_verified": True},
        notes=(
            f"mode={info['mode']}; capital={opt.cost:,.2f} {proj.currency}; "
            f"horizon={proj.horizon_label}",
        ),
    )


def allocate_decision_portfolio(
    projects: Sequence[DecisionPolicyResult],
    *,
    budget_currency: Optional[float] = None,
    max_projects: Optional[int] = None,
    capital_basis: str = "expected",
    work_budget_units: int = 50_000,
    optimizer: str = "exact_mckp",
) -> Dict[str, Any]:
    """Allocate capital across multi-action & check-first decisions via exact MCKP."""
    if not projects:
        raise DecisionError("at least one decision project is required")
    if budget_currency is not None and (
        not math.isfinite(budget_currency) or budget_currency < 0.0
    ):
        raise DecisionError(f"budget_currency must be non-negative, got {budget_currency!r}")
    if capital_basis not in ("expected", "worst_case_peak"):
        raise DecisionError(
            f"capital_basis must be 'expected' or 'worst_case_peak', got {capital_basis!r}"
        )
    currencies = {p.currency for p in projects}
    if len(currencies) > 1:
        raise DecisionError(f"portfolio projects must share one currency, got {sorted(currencies)}")
    currency = next(iter(currencies))

    raw_classes: List[List[KnapsackOption]] = []
    eligible: Dict[int, Tuple[DecisionPolicyResult, KnapsackOption, Dict[str, Dict[str, Any]]]] = {}
    quarantined: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for idx, proj in enumerate(projects):
        opts, meta = _project_candidates(idx, proj, capital_basis)
        if opts:
            raw_classes.append(opts)
            top = max(opts, key=lambda o: (o.net_voi, -o.cost, o.channel_id))
            eligible[idx] = (proj, top, meta)
        elif proj.verdict == "blocked_by_guardrail":
            quarantined.append(
                {
                    "case_id": proj.case_id,
                    "title": proj.title,
                    "verdict": proj.verdict,
                    "disqualified_options": [dict(d) for d in proj.disqualified_options],
                }
            )
        else:
            skipped.append(
                {
                    "case_id": proj.case_id,
                    "title": proj.title,
                    "verdict": proj.verdict,
                    "expected_net_currency": proj.expected_net_currency,
                }
            )

    try:
        solved = solve_measurement_mckp(
            raw_classes,
            budget_currency=budget_currency,
            max_deployments=max_projects,
            work_budget_units=work_budget_units,
            optimizer=optimizer,
        )
    except ValueError as exc:
        raise DecisionError(str(exc)) from exc

    chosen_opts: List[KnapsackOption] = solved["selected"]
    chosen_by_idx = {o.case_idx: o for o in chosen_opts}
    funded: List[Dict[str, Any]] = []
    deferred: List[Dict[str, Any]] = []
    accounts: List[RealValueAccount] = []

    for opt in chosen_opts:
        proj, _, meta = eligible[opt.case_idx]
        info = meta[opt.channel_id]
        funded.append(
            {
                "case_id": proj.case_id,
                "title": proj.title,
                "mode": info["mode"],
                "option_id": info["option_id"],
                "option_label": info["option_label"],
                "check_id": info["check_id"],
                "capital_allocated_currency": opt.cost,
                "expected_capital_currency": info["expected_capital_currency"],
                "peak_capital_currency": info["peak_capital_currency"],
                "expected_net_currency": opt.net_voi,
                "expected_exergy_avoided_mwh_ex": opt.avoided_exergy_mwh_ex,
                "expected_entropy_avoided_mj_per_k": opt.avoided_entropy_mj_per_k,
                "roi_multiple": opt.roi_multiple,
                "playbook": info["playbook"],
            }
        )
        accounts.append(_account_for_funded(proj, opt, info))

    for idx, (proj, top, meta) in eligible.items():
        if idx not in chosen_by_idx:
            info = meta[top.channel_id]
            deferred.append(
                {
                    "case_id": proj.case_id,
                    "title": proj.title,
                    "top_mode": info["mode"],
                    "top_choice": top.channel_id,
                    "capital_required_currency": top.cost,
                    "expected_net_currency": top.net_voi,
                }
            )
            if proj.accounts:
                accounts.append(proj.accounts[0])

    q_ids = {q["case_id"] for q in quarantined}
    for proj in projects:
        if proj.case_id in q_ids and proj.accounts:
            accounts.append(proj.accounts[-1])

    total_cap = math.fsum(r["capital_allocated_currency"] for r in funded)
    total_net = math.fsum(r["expected_net_currency"] for r in funded)
    total_mwh = math.fsum(r["expected_exergy_avoided_mwh_ex"] for r in funded)
    total_ent = math.fsum(r["expected_entropy_avoided_mj_per_k"] for r in funded)
    rem = None if budget_currency is None else max(0.0, budget_currency - total_cap)

    return {
        "currency": currency,
        "budget_currency": budget_currency,
        "max_projects": max_projects,
        "capital_basis": capital_basis,
        "capital_allocated_currency": total_cap,
        "budget_remaining_currency": rem,
        "funded_decisions": funded,
        "deferred_over_budget": deferred,
        "quarantined_guardrail_blocked": quarantined,
        "skipped_no_positive_option": skipped,
        "totals": {
            "funded_count": len(funded),
            "expected_net_currency": total_net,
            "expected_exergy_avoided_mwh_ex": total_mwh,
            "expected_entropy_avoided_mj_per_k": total_ent,
            "portfolio_net_return_on_capital": (total_net / total_cap)
            if total_cap > _EPS
            else None,
        },
        "portfolio_optimum": solved["portfolio_optimum"],
        "value_of_computation": solved["value_of_computation"],
        "accounting_summary": account_portfolio_summary(accounts),
    }
