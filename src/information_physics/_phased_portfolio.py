"""Multi-period phased MCKP allocation (discounts financial NPV only, never real units)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

from ._case_parse import parse_case
from ._schemas_tools import ALLOCATE_PORTFOLIO_SCHEMA
from ._strict import check_fields
from .decision_record import build_portfolio_decision_record
from .model import ValidationError
from .portfolio import allocate_portfolio


def _merge_two_ledger_totals(steps: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Sum undiscounted Two-Ledger real and financial totals across periods by party."""
    by_party: Dict[str, Dict[str, Any]] = {}
    for step in steps:
        for acct in step.get("two_ledger_totals", {}).get("by_party", ()):
            party = acct["party"]
            bucket = by_party.setdefault(
                party,
                {
                    "party": party,
                    "kinds": set(),
                    "financial_capture": {},
                    "real_consequences": {},
                    "limits": {},
                },
            )
            bucket["kinds"].update(acct.get("kinds", ()))
            for fc in acct.get("financial_capture", ()):
                ck = (fc["kind"], fc["currency"], fc["mechanism"])
                amt = fc["amount"]
                lo, hi = (
                    (float(amt["low"]), float(amt["high"]))
                    if isinstance(amt, dict)
                    else (float(amt), float(amt))
                )
                e = bucket["financial_capture"].setdefault(
                    ck,
                    {
                        "kind": fc["kind"],
                        "currency": fc["currency"],
                        "mechanism": fc["mechanism"],
                        "low": 0.0,
                        "high": 0.0,
                    },
                )
                e["low"] += lo
                e["high"] += hi
            for rc in acct.get("real_consequences", ()):
                rk = (rc["kind"], rc["metric"], rc["unit"], rc["fidelity"], rc["direction"])
                amt = rc["amount"]
                lo, hi = (
                    (float(amt["low"]), float(amt["high"]))
                    if isinstance(amt, dict)
                    else (float(amt), float(amt))
                )
                e = bucket["real_consequences"].setdefault(
                    rk,
                    {
                        "kind": rc["kind"],
                        "metric": rc["metric"],
                        "unit": rc["unit"],
                        "fidelity": rc["fidelity"],
                        "direction": rc["direction"],
                        "low": 0.0,
                        "high": 0.0,
                    },
                )
                e["low"] += lo
                e["high"] += hi
            for lk, lv in acct.get("limits", {}).items():
                prev = bucket["limits"].get(lk)
                if prev is None or lv == "breach" or (lv == "unverified" and prev != "breach"):
                    bucket["limits"][lk] = lv

    out: List[Dict[str, Any]] = []
    for party in sorted(by_party):
        b = by_party[party]
        caps = [
            {
                "kind": e["kind"],
                "currency": e["currency"],
                "mechanism": e["mechanism"],
                "amount": (
                    round(e["low"], 12)
                    if abs(e["high"] - e["low"]) <= 1e-12
                    else {"low": round(e["low"], 12), "high": round(e["high"], 12)}
                ),
            }
            for _k, e in sorted(b["financial_capture"].items())
        ]
        reals = [
            {
                "kind": e["kind"],
                "metric": e["metric"],
                "unit": e["unit"],
                "fidelity": e["fidelity"],
                "direction": e["direction"],
                "amount": (
                    round(e["low"], 12)
                    if abs(e["high"] - e["low"]) <= 1e-12
                    else {"low": round(e["low"], 12), "high": round(e["high"], 12)}
                ),
            }
            for _k, e in sorted(b["real_consequences"].items())
        ]
        out.append(
            {
                "party": party,
                "kinds": sorted(b["kinds"]),
                "financial_capture": caps,
                "real_consequences": reals,
                "limits": dict(sorted(b["limits"].items())),
                "real_consequences_discounted": False,
                "shadow_prices_invented": False,
            }
        )
    return {"by_party": out, "real_consequences_discounted": False, "shadow_prices_invented": False}


def _check_periods(
    payload: Mapping[str, Any], raw_cases: Sequence[Any], raw_periods: Sequence[Any]
) -> None:
    misplaced = [k for k in ("budget_currency", "max_projects") if payload.get(k) is not None]
    if misplaced:
        raise ValidationError(f"with 'periods', set {misplaced} on each period, not at the top")
    # Parse every case now: one that no period makes eligible would otherwise go unchecked.
    case_ids = {parse_case(c).id for c in raw_cases}
    fields = ALLOCATE_PORTFOLIO_SCHEMA["properties"]["periods"]["items"]["properties"]
    for idx, period in enumerate(raw_periods):
        check_fields(period, fields, f"periods[{idx}]")
        unknown = sorted({str(x) for x in period.get("eligible_case_ids") or ()} - case_ids)
        if unknown:
            raise ValidationError(f"periods[{idx}]: eligible_case_ids {unknown} match no case")


def allocate_phased_portfolio(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Allocate competing Cases across sequential periods via exact MCKP."""
    raw_cases = payload.get("cases")
    raw_periods = payload.get("periods")
    if not isinstance(raw_cases, Sequence) or isinstance(raw_cases, (str, bytes)) or not raw_cases:
        raise ValidationError("cases must be a non-empty list")
    if (
        not isinstance(raw_periods, Sequence)
        or isinstance(raw_periods, (str, bytes))
        or not raw_periods
    ):
        raise ValidationError("periods must be a non-empty list")
    _check_periods(payload, raw_cases, raw_periods)
    discount_rate = float(payload.get("discount_rate", 0.0))
    if not math.isfinite(discount_rate) or discount_rate < 0.0:
        raise ValidationError(f"discount_rate must be finite and >= 0, got {discount_rate!r}")

    capital_basis = str(payload.get("capital_basis", "expected"))
    optimizer = str(payload.get("optimizer", "exact_mckp"))
    work_budget_units = int(payload.get("work_budget_units", 50_000))

    remaining = list(raw_cases)
    carryover = 0.0
    period_allocs: List[Dict[str, Any]] = []
    funded_all: List[Dict[str, Any]] = []
    quarantined_by_id: Dict[str, Dict[str, Any]] = {}
    case_records_by_id: Dict[str, Dict[str, Any]] = {}
    step_results: List[Dict[str, Any]] = []
    total_allocated = 0.0
    total_budget_supplied = 0.0
    any_budget = False
    total_net = 0.0
    total_disc_net = 0.0
    currency: Optional[str] = None

    for idx, pspec in enumerate(raw_periods):
        pid = str(pspec.get("id") or f"period_{idx + 1}")
        raw_b = pspec.get("budget_currency")
        if raw_b is not None:
            b_val = float(raw_b)
            if not math.isfinite(b_val) or b_val < 0.0:
                raise ValidationError(f"period {pid!r}: budget_currency must be >= 0")
            eff_b: Optional[float] = b_val + carryover
            total_budget_supplied += b_val
            any_budget = True
        else:
            eff_b = None
        df = (
            float(pspec["discount_factor"])
            if pspec.get("discount_factor") is not None
            else (1.0 / ((1.0 + discount_rate) ** idx))
        )
        if not math.isfinite(df) or df <= 0.0:
            raise ValidationError(f"period {pid!r}: discount_factor must be > 0")
        rollover = bool(pspec.get("rollover_unused", False))
        allowed = (
            {str(x) for x in pspec["eligible_case_ids"]}
            if pspec.get("eligible_case_ids") is not None
            else None
        )
        pool = [c for c in remaining if allowed is None or str(c.get("id")) in allowed]
        if not pool:
            period_allocs.append(
                {
                    "period_id": pid,
                    "effective_budget_currency": eff_b,
                    "capital_allocated_currency": 0.0,
                    "unused_budget_currency": eff_b,
                    "discount_factor": round(df, 12),
                    "funded_commitments": [],
                }
            )
            carryover = (eff_b or 0.0) if (rollover and eff_b is not None) else 0.0
            continue

        step = allocate_portfolio(
            {
                "cases": pool,
                "budget_currency": eff_b,
                "max_projects": pspec.get("max_projects"),
                "capital_basis": capital_basis,
                "optimizer": optimizer,
                "work_budget_units": work_budget_units,
            }
        )
        currency = step["currency"]
        step_results.append(step)
        for q in step["quarantined_blocked_by_limit"]:
            quarantined_by_id[q["case_id"]] = q
        for rec in step["decision_record"]["cases"]:
            case_records_by_id[rec["case_id"]] = rec

        funded_ids = set()
        step_funded: List[Dict[str, Any]] = []
        for item in step["funded_commitments"]:
            tagged = {**item, "period_id": pid, "discount_factor": round(df, 12)}
            step_funded.append(tagged)
            funded_all.append(tagged)
            funded_ids.add(item["case_id"])
            total_disc_net += float(item["expected_net_currency"]) * df

        step_alloc = float(step["capital_allocated_currency"])
        step_unused = None if eff_b is None else max(0.0, eff_b - step_alloc)
        carryover = step_unused if (rollover and step_unused is not None) else 0.0
        total_allocated += step_alloc
        total_net += float(step["totals"]["expected_net_currency"])
        period_allocs.append(
            {
                "period_id": pid,
                "effective_budget_currency": eff_b,
                "capital_allocated_currency": round(step_alloc, 12),
                "unused_budget_currency": round(step_unused, 12)
                if step_unused is not None
                else None,
                "discount_factor": round(df, 12),
                "funded_commitments": step_funded,
                "portfolio_optimum": step["portfolio_optimum"],
            }
        )
        remaining = [
            c
            for c in remaining
            if str(c.get("id")) not in funded_ids and str(c.get("id")) not in quarantined_by_id
        ]

    unfunded = [
        {"case_id": str(c.get("id")), "title": str(c.get("title", c.get("id")))} for c in remaining
    ]
    quarantined = list(quarantined_by_id.values())
    dec_record = build_portfolio_decision_record(
        funded=funded_all, quarantined=quarantined, case_records=list(case_records_by_id.values())
    )
    return {
        "currency": currency or str(raw_cases[0].get("currency", "USD")),
        "capital_basis": capital_basis,
        "budget_currency": round(total_budget_supplied, 12) if any_budget else None,
        "capital_allocated_currency": round(total_allocated, 12),
        "remaining_budget_currency": (
            round(max(0.0, total_budget_supplied - total_allocated), 12) if any_budget else None
        ),
        "period_count": len(raw_periods),
        "period_allocations": period_allocs,
        "funded_commitments": funded_all,
        "unfunded_cases": unfunded,
        "quarantined_blocked_by_limit": quarantined,
        "totals": {
            "expected_net_currency": round(total_net, 12),
            "discounted_expected_net_currency": round(total_disc_net, 12),
            "real_consequences_discounted": False,
        },
        "two_ledger_totals": _merge_two_ledger_totals(step_results),
        "decision_record": dec_record,
    }
