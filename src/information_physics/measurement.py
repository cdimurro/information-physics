"""Tools price_measurement and rank_measurements: what each candidate check is worth."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from ._case_parse import parse_case
from ._decision_core import eval_actions_on_posterior
from ._decision_limits import effective_case_limits
from ._schemas_tools import PRICE_MEASUREMENT_SCHEMA, RANK_MEASUREMENTS_SCHEMA
from ._strict import check_fields
from .decision import evaluate_case
from .model import ValidationError

_EPS = 1e-12
_NO_ACTION = "No action passes the limits without a check, so price does not decide."


def _evaluate(payload: Mapping[str, Any], tool: str) -> Tuple[Dict[str, Any], Optional[tuple]]:
    """Run evaluate_case and find the best [low, high] net of acting with no check."""
    raw = payload.get("case")
    if not isinstance(raw, Mapping):
        raise ValidationError(f"{tool}: 'case' must be an evaluate_case input object")
    result = evaluate_case(raw)
    if not result["channel_evaluations"]:
        raise ValidationError(f"{tool}: case has no candidate_channels to price")
    case = parse_case(raw)
    allowed, _ = eval_actions_on_posterior(
        case, result["posterior_worlds"], effective_case_limits(case)
    )
    if not allowed:
        return result, None
    # evaluate_case reports 0 here when acting now is undecided, which overstates a check.
    return result, (
        max(float(a["net_low"]) for a in allowed),
        max(float(a["net_high"]) for a in allowed),
    )


def _row(ev: Mapping[str, Any], act_now: Optional[tuple]) -> Dict[str, Any]:
    cost = float(ev["cost_amount"])
    row: Dict[str, Any] = {
        "channel_id": ev["channel_id"],
        "listed_cost": cost,
        "priceable": False,
        "max_price_low": None,
        "max_price_high": None,
        "value_after_cost_low": None,
        "value_after_cost_high": None,
        "worth_listed_cost": None,
        "expected_capital": ev["expected_capital"],
    }
    if ev["indeterminate_branch"]:
        row["reason"] = "Some result of this check cannot be decided from the value ranges."
        return row
    if not ev["admissible"]:
        row["reason"] = "Some result of this check leaves no action that passes the limits."
        return row
    now_low, now_high = act_now if act_now else (0.0, 0.0)
    low = round(float(ev["net_low"]) - now_high, 12)
    high = round(float(ev["net_high"]) - now_low, 12)
    row.update(
        priceable=True,
        max_price_low=round(max(0.0, cost + low), 12),
        max_price_high=round(max(0.0, cost + high), 12),
        value_after_cost_low=low,
        value_after_cost_high=high,
        worth_listed_cost=True if low > _EPS else (False if high <= _EPS else None),
    )
    return row


def _money(low: float, high: float, currency: str) -> str:
    if abs(high - low) <= _EPS:
        return f"{low:,.2f} {currency}"
    return f"{low:,.2f} to {high:,.2f} {currency}"


def _describe(row: Mapping[str, Any], currency: str) -> str:
    name = f"Check '{row['channel_id']}'"
    if not row["priceable"]:
        return f"{name}: no price. {row['reason']}"
    worth = {True: "worth it", False: "not worth it", None: "depends on the value ranges"}
    return (
        f"{name}: worth paying at most "
        f"{_money(row['max_price_low'], row['max_price_high'], currency)}; listed at "
        f"{row['listed_cost']:,.2f} {currency} ({worth[row['worth_listed_cost']]})."
    )


def price_measurement(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Return the most one candidate check is worth paying for."""
    check_fields(payload, PRICE_MEASUREMENT_SCHEMA["properties"], "price_measurement")
    result, act_now = _evaluate(payload, "price_measurement")
    evals = {ev["channel_id"]: ev for ev in result["channel_evaluations"]}
    channel_id = payload.get("channel_id")
    if channel_id is None and len(evals) == 1:
        channel_id = next(iter(evals))
    if channel_id not in evals:
        raise ValidationError(f"price_measurement: set channel_id to one of {sorted(evals)}")
    row = _row(evals[channel_id], act_now)
    del row["expected_capital"]
    display = _describe(row, result["currency"])
    if act_now is None:
        display = f"{display} {_NO_ACTION}"
    return {
        "case_id": result["case_id"],
        "currency": result["currency"],
        **row,
        "action_available_without_check": act_now is not None,
        "verdict": result["verdict"],
        "display": display,
    }


def rank_measurements(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Rank every candidate check by its value after cost, lowest estimate first."""
    check_fields(payload, RANK_MEASUREMENTS_SCHEMA["properties"], "rank_measurements")
    result, act_now = _evaluate(payload, "rank_measurements")
    rows = [_row(ev, act_now) for ev in result["channel_evaluations"]]
    # Ties break as in evaluate_case: less capital first, then the later channel id.
    rows.sort(key=lambda r: r["channel_id"], reverse=True)
    rows.sort(
        key=lambda r: (
            not r["priceable"],
            -(r["value_after_cost_low"] or 0.0),
            -(r["value_after_cost_high"] or 0.0),
            float(r["expected_capital"]),
        )
    )
    lines: List[str] = []
    for position, row in enumerate(rows, start=1):
        del row["expected_capital"]
        row["rank"] = position if row["priceable"] else None
        lines.append(f"{row['rank'] or '-'}. {_describe(row, result['currency'])}")
    if act_now is None:
        lines.append(_NO_ACTION)
    return {
        "case_id": result["case_id"],
        "currency": result["currency"],
        "verdict": result["verdict"],
        "recommended_channel_id": result["recommended_channel_id"],
        "action_available_without_check": act_now is not None,
        "ranking": rows,
        "display": "\n".join(lines),
    }
