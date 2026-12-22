"""Tool 3 (allocate_portfolio): Exact MCKP capital & channel allocation with limit quarantine."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from ._case_parse import parse_case
from ._decision_intervals import aggregate_two_ledger
from ._mckp import PortfolioOption, prune_dominated_options, solve_mckp
from ._portfolio_options import extract_case_options
from ._schemas_tools import ALLOCATE_PORTFOLIO_SCHEMA
from ._strict import check_fields
from .decision_record import build_portfolio_decision_record
from .model import ValidationError, ValueVector
from .model_case import Case


def allocate_portfolio(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Allocate constrained capital across Cases via exact MCKP while quarantining blocked cases."""
    check_fields(payload, ALLOCATE_PORTFOLIO_SCHEMA["properties"], "allocate_portfolio")
    if payload.get("periods") is not None:
        from ._phased_portfolio import allocate_phased_portfolio

        return allocate_phased_portfolio(payload)

    if payload.get("discount_rate"):
        raise ValidationError("discount_rate only applies when 'periods' is given")

    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, Sequence) or isinstance(raw_cases, (str, bytes)) or not raw_cases:
        raise ValidationError("cases must be a non-empty list")

    cases = [parse_case(c) for c in raw_cases]
    seen_ids: set[str] = set()
    for c in cases:
        if c.id in seen_ids:
            raise ValidationError(f"duplicate case id {c.id!r} in portfolio")
        seen_ids.add(c.id)
    currencies = {c.currency for c in cases}
    if len(currencies) > 1:
        raise ValidationError(f"portfolio cases must share one currency, got {sorted(currencies)}")
    currency = next(iter(currencies))

    raw_budget = payload.get("budget_currency")
    budget: Optional[float] = None
    if raw_budget is not None:
        budget = float(raw_budget)
        if not math.isfinite(budget) or budget < 0.0:
            raise ValidationError(f"budget_currency must be finite and >= 0, got {raw_budget!r}")

    raw_max = payload.get("max_projects")
    max_projects: Optional[int] = None
    if raw_max is not None:
        if isinstance(raw_max, bool) or not isinstance(raw_max, int) or raw_max < 0:
            raise ValidationError(f"max_projects must be an int >= 0, got {raw_max!r}")
        max_projects = raw_max

    capital_basis = str(payload.get("capital_basis", "expected"))
    if capital_basis not in ("expected", "worst_case_peak"):
        raise ValidationError("capital_basis must be 'expected' or 'worst_case_peak'")
    optimizer = str(payload.get("optimizer", "exact_mckp"))
    if optimizer not in ("exact_mckp", "greedy"):
        raise ValidationError("optimizer must be 'exact_mckp' or 'greedy'")
    work_budget_units = int(payload.get("work_budget_units", 50_000))
    if work_budget_units < 1:
        raise ValidationError("work_budget_units must be >= 1")

    classes: List[List[PortfolioOption]] = []
    quarantined: List[Dict[str, Any]] = []
    case_records: List[Dict[str, Any]] = []
    pruned_total = 0
    non_blocked_cases: List[Case] = []

    for idx, case in enumerate(cases):
        opts, quar, crec = extract_case_options(idx, case, capital_basis)
        case_records.append(crec)
        if quar is not None:
            quarantined.append(quar)
            continue
        non_blocked_cases.append(case)
        kept, pruned = prune_dominated_options(opts, budget)
        pruned_total += pruned
        if kept:
            classes.append(kept)

    solved = solve_mckp(classes, budget, max_projects, work_budget_units, optimizer=optimizer)
    chosen: List[PortfolioOption] = solved["chosen"]
    chosen.sort(key=lambda o: (o.case_idx, o.case_id))

    funded_ids = {o.case_id for o in chosen}
    funded_rows: List[Dict[str, Any]] = []
    all_wvecs: List[Tuple[float, ValueVector]] = []
    all_extra: List[Tuple[str, float, str, str]] = []
    merged_limits: Dict[str, str] = {}
    for opt in chosen:
        det = opt.detail
        all_wvecs.extend(det["weighted_vectors"])
        all_extra.extend(det["extra_costs"])
        for k, v in det["case_limits"].items():
            merged_limits[f"{opt.case_id}:{k}"] = v
        row: Dict[str, Any] = {
            "case_id": opt.case_id,
            "title": opt.title,
            "mode": opt.mode,
            "target_id": opt.target_id,
            "capital_used_currency": round(opt.cost, 12),
            "expected_capital_currency": round(opt.expected_capital, 12),
            "peak_capital_currency": round(opt.peak_capital, 12),
            "expected_net_currency": det["expected_net_currency"],
            "incremental_net_currency": det["incremental_net_currency"],
            "breach_report": det["breach_report"],
        }
        if opt.mode == "upgrade_channel":
            row["signal_playbook"] = det["signal_playbook"]
        funded_rows.append(row)

    unfunded = [
        {"case_id": c.id, "title": c.title, "reason": "not selected under budget or project cap"}
        for c in non_blocked_cases
        if c.id not in funded_ids
    ]
    cap_used = math.fsum(o.cost for o in chosen)
    total_exp_net = math.fsum(float(o.detail["expected_net_currency"]) for o in chosen)
    two_ledger = aggregate_two_ledger(all_wvecs, case_limits=merged_limits, extra_costs=all_extra)
    dec_record = build_portfolio_decision_record(
        funded=funded_rows, quarantined=quarantined, case_records=case_records
    )

    return {
        "currency": currency,
        "capital_basis": capital_basis,
        "budget_currency": budget,
        "max_projects": max_projects,
        "capital_allocated_currency": round(cap_used, 12),
        "remaining_budget_currency": (
            round(max(0.0, budget - cap_used), 12) if budget is not None else None
        ),
        "funded_commitments": funded_rows,
        "unfunded_cases": unfunded,
        "quarantined_blocked_by_limit": quarantined,
        "portfolio_optimum": {
            "optimizer": optimizer,
            "exact_optimum_certified": solved["exact_optimum_certified"],
            "optimal_incremental_net_currency": round(float(solved["optimal_value"]), 12),
            "certified_upper_bound_currency": round(float(solved["certified_upper_bound"]), 12),
            "root_lp_upper_bound_currency": round(float(solved["root_upper_bound"]), 12),
            "greedy_baseline_currency": round(float(solved["greedy_value"]), 12),
            "voc_gain_over_greedy_currency": round(float(solved["voc_currency"]), 12),
            "dominated_options_pruned": pruned_total,
            "bnb_nodes_explored": solved["nodes_explored"],
            "supporting_lemmas": [
                "dominance_pruning_exact",
                "relaxation_certificate_exact",
                "voc_nonnegative",
            ],
        },
        "totals": {
            "expected_net_currency": round(total_exp_net, 12),
            "expected_capital_currency": round(math.fsum(o.expected_capital for o in chosen), 12),
            "peak_capital_currency": round(math.fsum(o.peak_capital for o in chosen), 12),
        },
        "two_ledger_totals": two_ledger,
        "decision_record": dec_record,
    }
