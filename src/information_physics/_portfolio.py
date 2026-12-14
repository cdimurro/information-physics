"""Measurement-budget allocation (exact MCKP + VoC), accounts, and dict parsing."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from ._portfolio_opt import KnapsackOption, option_from_measurement_item
from ._portfolio_voc import solve_measurement_mckp
from .accounts import RealValueAccount, account_portfolio_summary, build_real_value_account
from .channels import ObservationChannel, blind_channel
from .identification import WorldState
from .measurement import MeasurementEconomics, MeasurementError, price_measurement, sensor_channel


def build_measurement_accounts(
    *,
    case_id: str,
    title: str,
    currency: str,
    horizon_label: str,
    affected_party: str,
    current_channel: ObservationChannel,
    current_fidelity: str,
    measured_fidelity: str,
    current_cleared: bool,
    blind_mwh: float,
    blind_ent: float,
    blind_money: float,
    exergy_price_per_mwh_ex: float,
    guardrails: Optional[Mapping[str, Optional[bool]]],
    top: Optional[Mapping[str, Any]],
) -> Tuple[RealValueAccount, Optional[RealValueAccount]]:
    """Build status-quo and recommended non-compensatory measurement accounts."""
    status_quo = build_real_value_account(
        id=f"{case_id}:status_quo",
        label=f"{title} (status quo: {current_channel.id})",
        account_type="asset_state",
        affected_party=affected_party,
        unit="MWh_ex",
        currency=currency,
        fidelity_tier=current_fidelity,
        dimensions={"exergy_capacity_mwh_ex": 0.0},
        protected_threshold_met=current_cleared if current_fidelity != "F0" else None,
        guardrails=guardrails,
        notes=(
            f"blindness cost = {blind_mwh:.4g} MWh_ex ({blind_ent:.4g} MJ/K, "
            f"{blind_money:,.2f} {currency} at {exergy_price_per_mwh_ex:g} {currency}/MWh_ex)",
        ),
    )
    if top is None:
        return status_quo, None
    eff_guardrails: Dict[str, Optional[bool]] = dict(guardrails or {})
    eff_guardrails.setdefault("physical_state_guardrail_screened", bool(top["guardrail_cleared"]))
    recommended = build_real_value_account(
        id=f"{case_id}:{top['channel_id']}",
        label=f"{title} ({top['channel_id']})",
        account_type="intervention_change",
        affected_party=affected_party,
        unit="MWh_ex",
        currency=currency,
        fidelity_tier=measured_fidelity,
        dimensions={
            "exergy_destruction_avoided_mwh_ex": float(top["incremental_evsi_mwh_ex"]),
            "entropy_avoided_mj_per_k": float(top["incremental_entropy_avoided_mj_per_k"]),
            "financial_cash_flow": float(top["net_voi_currency"]),
        },
        guardrails=eff_guardrails,
        notes=(
            f"cost={top['measurement_cost_currency']:,.2f} {currency}; "
            f"gross={top['gross_savings_currency']:,.2f} {currency}; "
            f"horizon={horizon_label}",
        ),
    )
    return status_quo, recommended


def _parse_channel_item(
    item: Mapping[str, Any], worlds: Sequence[WorldState]
) -> ObservationChannel:
    if "matrix" in item:
        return ObservationChannel(
            id=str(item["id"]),
            matrix={str(w): dict(row) for w, row in dict(item["matrix"]).items()},
            description=str(item.get("description", "")),
            cost=float(item.get("cost", 0.0)),
        )
    if "accuracy" in item:
        return sensor_channel(
            str(item["id"]),
            worlds,
            accuracy=float(item["accuracy"]),
            cost=float(item.get("cost", 0.0)),
            description=str(item.get("description", "")),
        )
    return blind_channel(
        [w.id for w in worlds],
        id=str(item["id"]),
        description=str(item.get("description", "F0 blind baseline")),
        cost=float(item.get("cost", 0.0)),
    )


def price_measurement_from_dict(payload: Mapping[str, Any]) -> MeasurementEconomics:
    """Parse a JSON payload (supporting shorthand ``accuracy`` sensors) and evaluate it."""
    worlds = [
        WorldState(
            id=str(w["id"]),
            description=str(w.get("description", "")),
            value=float(w.get("value", 0.0)),
            probability=w.get("probability"),
            protected_requirement_met=bool(w.get("protected_requirement_met", True)),
            exergy_destroyed_mwh=w.get("exergy_destroyed_mwh"),
        )
        for w in payload["worlds"]
    ]
    current_raw = payload.get("current_channel")
    current = (
        _parse_channel_item(current_raw, worlds)
        if isinstance(current_raw, Mapping)
        else blind_channel([w.id for w in worlds], id="F0_blind_baseline")
    )
    candidates = [
        _parse_channel_item(item, worlds) for item in (payload.get("candidate_measurements") or ())
    ]
    return price_measurement(
        case_id=str(payload.get("case_id", "measurement-case")),
        title=str(payload.get("title", "Physical measurement evaluation")),
        worlds=worlds,
        current_channel=current,
        candidate_measurements=candidates,
        exergy_price_per_mwh_ex=float(payload["exergy_price_per_mwh_ex"]),
        currency=str(payload.get("currency", "USD")),
        sink_c=float(payload.get("sink_c", 20.0)),
        affected_party=str(payload.get("affected_party", "facility_operator")),
        current_fidelity=str(payload.get("current_fidelity", "F0")),
        measured_fidelity=str(payload.get("measured_fidelity", "F2")),
        guardrails=payload.get("guardrails"),
        horizon_label=str(payload.get("horizon_label", "annual")),
    )


def _account_for_choice(case: MeasurementEconomics, opt: KnapsackOption) -> RealValueAccount:
    rec = case.recommended_account
    if rec is not None and case.recommended_measurement is not None:
        if case.recommended_measurement["channel_id"] == opt.channel_id:
            return rec
    return build_real_value_account(
        id=f"{case.case_id}:{opt.channel_id}",
        label=f"{case.title} ({opt.channel_id})",
        account_type="intervention_change",
        affected_party=case.status_quo_account.affected_party,
        unit="MWh_ex",
        currency=case.currency,
        fidelity_tier=rec.fidelity_tier if rec is not None else "F2",
        dimensions={
            "exergy_destruction_avoided_mwh_ex": opt.avoided_exergy_mwh_ex,
            "entropy_avoided_mj_per_k": opt.avoided_entropy_mj_per_k,
            "financial_cash_flow": opt.net_voi,
        },
        guardrails=dict(rec.guardrails) if rec is not None else None,
        notes=(
            f"cost={opt.cost:,.2f} {case.currency}; "
            f"gross={opt.gross_savings:,.2f} {case.currency}; "
            f"horizon={case.horizon_label}",
        ),
    )


def rank_measurement_portfolio(
    cases: Sequence[MeasurementEconomics],
    *,
    budget_currency: Optional[float] = None,
    max_deployments: Optional[int] = None,
    work_budget_units: int = 50_000,
    optimizer: str = "exact_mckp",
) -> Dict[str, Any]:
    """Allocate a measurement budget across blind assets via exact MCKP + VoC audit.

    Feeds all admissible ``deploy`` sensors per asset into an exact Multiple-Choice
    Knapsack solver (with optional ``max_deployments`` cardinality cap) while
    quarantining guardrail-blocked cases so dollar ROI never overrides physical
    safety, covenant, or compliance limits.
    """
    if not cases:
        raise MeasurementError("at least one measurement case is required")
    if budget_currency is not None and (
        not math.isfinite(budget_currency) or budget_currency < 0.0
    ):
        raise MeasurementError(f"budget_currency must be non-negative, got {budget_currency!r}")

    currencies = {c.currency for c in cases}
    if len(currencies) > 1:
        raise MeasurementError(f"portfolio cases must share one currency, got {sorted(currencies)}")
    currency = next(iter(currencies))

    raw_classes: List[List[KnapsackOption]] = []
    eligible_cases: Dict[int, Tuple[MeasurementEconomics, KnapsackOption]] = {}
    quarantined: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []

    for idx, case in enumerate(cases):
        top = case.recommended_measurement
        if top is None:
            continue
        deploy_opts = [
            option_from_measurement_item(idx, case.case_id, case.title, item)
            for item in case.ranked_measurements
            if item["channel_id"] != case.current_channel_id
            and item["recommended_action"] == "deploy"
        ]
        if deploy_opts:
            raw_classes.append(deploy_opts)
            eligible_cases[idx] = (case, deploy_opts[0])
        elif top["recommended_action"] == "blocked_by_guardrail":
            quarantined.append(
                {
                    "case_id": case.case_id,
                    "title": case.title,
                    "channel_id": top["channel_id"],
                    "reasons": (
                        list(case.recommended_account.inadmissibility_reasons)
                        if case.recommended_account is not None
                        else ["guardrail unresolved"]
                    ),
                }
            )
        else:
            skipped.append(
                {
                    "case_id": case.case_id,
                    "title": case.title,
                    "channel_id": top["channel_id"],
                    "net_voi_currency": top["net_voi_currency"],
                    "reason": top["recommended_action"],
                }
            )

    try:
        opt_res = solve_measurement_mckp(
            raw_classes,
            budget_currency=budget_currency,
            max_deployments=max_deployments,
            work_budget_units=work_budget_units,
            optimizer=optimizer,
        )
    except ValueError as exc:
        raise MeasurementError(str(exc)) from exc

    selected_opts: List[KnapsackOption] = opt_res["selected"]
    selected_by_idx = {o.case_idx: o for o in selected_opts}
    selected = [o.to_row() for o in selected_opts]
    deferred: List[Dict[str, Any]] = []
    accounts: List[RealValueAccount] = []

    for idx, (case, top_opt) in eligible_cases.items():
        if idx in selected_by_idx:
            accounts.append(_account_for_choice(case, selected_by_idx[idx]))
        else:
            deferred.append(top_opt.to_row())
            accounts.append(case.status_quo_account)

    quarantined_ids = {q["case_id"] for q in quarantined}
    for case in cases:
        if case.case_id in quarantined_ids and case.recommended_account is not None:
            accounts.append(case.recommended_account)

    total_cost = math.fsum(r["measurement_cost_currency"] for r in selected)
    total_gross = math.fsum(r["gross_savings_currency"] for r in selected)
    total_net = math.fsum(r["net_voi_currency"] for r in selected)
    remaining = None if budget_currency is None else max(0.0, budget_currency - total_cost)
    return {
        "currency": currency,
        "budget_currency": budget_currency,
        "capital_allocated_currency": total_cost,
        "budget_remaining_currency": remaining,
        "total_blindness_cost": {
            "mwh_ex": math.fsum(c.blindness_cost_mwh_ex for c in cases),
            "mj_per_k": math.fsum(c.blindness_cost_mj_per_k for c in cases),
            "currency": currency,
            "amount": math.fsum(c.blindness_cost_currency for c in cases),
        },
        "selected_measurements": selected,
        "deferred_over_budget": deferred,
        "quarantined_guardrail_blocked": quarantined,
        "skipped_negative_net_voi": skipped,
        "portfolio_optimum": opt_res["portfolio_optimum"],
        "value_of_computation": opt_res["value_of_computation"],
        "totals": {
            "avoided_exergy_mwh_ex": math.fsum(r["avoided_exergy_mwh_ex"] for r in selected),
            "avoided_entropy_mj_per_k": math.fsum(r["avoided_entropy_mj_per_k"] for r in selected),
            "gross_savings_currency": total_gross,
            "net_voi_currency": total_net,
            "portfolio_roi_multiple": (total_gross / total_cost) if total_cost > 0.0 else None,
        },
        "accounting_summary": account_portfolio_summary(accounts),
    }
