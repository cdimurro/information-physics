"""Account builders and JSON payload parsers for closed-loop decision policies."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from ._decision_portfolio import allocate_decision_portfolio
from ._phased_portfolio import allocate_phased_decision_portfolio
from ._priors import resolve_worlds_payload
from ._sensitivity import compute_decision_break_even
from .accounts import RealValueAccount, build_real_value_account
from .channels import ObservationChannel, blind_channel
from .decision_policy import (
    DecisionError,
    DecisionOption,
    DecisionPolicyResult,
    evaluate_decision_policy,
)
from .identification import WorldState
from .measurement import sensor_channel


def summarize_verdict(
    *,
    verdict: str,
    currency: str,
    blind_opt: Optional[DecisionOption],
    best_check: Optional[Mapping[str, Any]],
    exp_net: float,
    exp_mwh: float,
    evpi_cur: float,
) -> str:
    """Emit a single plain-English recommendation sentence."""
    if verdict == "check_first" and best_check is not None:
        return (
            f"CHECK FIRST: run {best_check['channel_id']!r} "
            f"(cost {float(best_check['check_cost_currency']):,.2f} {currency}) before committing "
            f"capital; expected net value {exp_net:+,.2f} {currency} "
            f"(+{float(best_check['net_gain_over_act_now_currency']):,.2f} {currency} over acting "
            f"now, {exp_mwh:.4g} MWh_ex avoided)."
        )
    if verdict == "act_now" and blind_opt is not None:
        return (
            f"ACT NOW: execute {blind_opt.label!r} ({blind_opt.id}); expected net value "
            f"{exp_net:+,.2f} {currency}, {exp_mwh:.4g} MWh_ex avoided "
            f"(max possible gain from further checks is {evpi_cur:,.2f} {currency})."
        )
    if verdict == "do_not_act":
        return "DO NOT ACT: keep status quo / walk away; no admissible paid option creates value."
    return (
        "BLOCKED BY GUARDRAIL: no admissible option exists under current evidence and no "
        "available check clears the breached or unverified guardrail."
    )


def build_decision_accounts(
    *,
    case_id: str,
    title: str,
    currency: str,
    horizon_label: str,
    verdict: str,
    current_fidelity: str,
    verified_fidelity: str,
    options: Sequence[DecisionOption],
    prior: Mapping[str, float],
    blind_opt: Optional[DecisionOption],
    best_check: Optional[Mapping[str, Any]],
    exp_net: float,
    exp_mwh: float,
    exp_ent: float,
    case_guardrails: Mapping[str, Optional[bool]],
) -> List[RealValueAccount]:
    """Construct non-compensatory primary + affected-party accounts for the verdict."""
    party = blind_opt.affected_party if blind_opt is not None else options[0].affected_party
    status_quo = build_real_value_account(
        id=f"{case_id}:status_quo",
        label=f"{title} (status quo before action)",
        account_type="asset_state",
        affected_party=party,
        unit="MWh_ex",
        currency=currency,
        fidelity_tier=current_fidelity,
        dimensions={"exergy_capacity_mwh_ex": 0.0},
        protected_threshold_met=None if current_fidelity == "F0" else (blind_opt is not None),
        guardrails=case_guardrails or None,
        notes=(f"verdict={verdict}; horizon={horizon_label}",),
    )
    eff_guards: Dict[str, Optional[bool]] = dict(case_guardrails)
    eff_guards.setdefault("decision_guardrails_verified", verdict != "blocked_by_guardrail")
    rec_label = (
        f"{title} (check_first: {best_check['channel_id']})"
        if verdict == "check_first" and best_check is not None
        else f"{title} ({blind_opt.id if blind_opt else 'blocked'})"
    )
    rec = build_real_value_account(
        id=f"{case_id}:recommended",
        label=rec_label,
        account_type="intervention_change",
        affected_party=party,
        unit="MWh_ex",
        currency=currency,
        fidelity_tier=verified_fidelity if verdict != "blocked_by_guardrail" else "F0",
        dimensions={
            "financial_cash_flow": exp_net,
            "exergy_destruction_avoided_mwh_ex": exp_mwh,
            "entropy_avoided_mj_per_k": exp_ent,
        },
        guardrails=eff_guards,
        notes=(f"verdict={verdict}; horizon={horizon_label}",),
    )
    accounts = [status_quo, rec]

    if verdict == "act_now" and blind_opt is not None and blind_opt.externalities_by_world:
        ext_by_party: Dict[str, Dict[str, float]] = {}
        for wid, p in prior.items():
            for ext_party, dims in blind_opt.externalities_by_world.get(wid, {}).items():
                bucket = ext_by_party.setdefault(ext_party, {})
                for dim, val in dims.items():
                    bucket[dim] = bucket.get(dim, 0.0) + p * float(val)
        for ext_party, dims in sorted(ext_by_party.items()):
            accounts.append(
                build_real_value_account(
                    id=f"{case_id}:externality:{ext_party}",
                    label=f"{title} (externality on {ext_party})",
                    account_type="mechanism_impact",
                    affected_party=ext_party,
                    unit="MWh_ex",
                    fidelity_tier=verified_fidelity,
                    dimensions=dims,
                    protected_threshold_met=True,
                    notes=("unpriced affected-party consequence; no shadow price invented",),
                )
            )
    return accounts


def _parse_channel(raw: Mapping[str, Any], worlds: Sequence[WorldState]) -> ObservationChannel:
    cid = str(raw["id"])
    if "matrix" in raw:
        return ObservationChannel(
            id=cid,
            matrix={str(w): dict(row) for w, row in dict(raw["matrix"]).items()},
            description=str(raw.get("description", "")),
            cost=float(raw.get("cost", 0.0)),
        )
    if "accuracy" in raw:
        return sensor_channel(
            cid,
            worlds,
            accuracy=float(raw["accuracy"]),
            cost=float(raw.get("cost", 0.0)),
            description=str(raw.get("description", "")),
        )
    return blind_channel(
        [w.id for w in worlds],
        id=cid,
        description=str(raw.get("description", "")),
        cost=float(raw.get("cost", 0.0)),
    )


def _protected_requirement(world: Mapping[str, Any]) -> Optional[bool]:
    value = world.get("protected_requirement_met", True)
    if value is not None and not isinstance(value, bool):
        raise DecisionError("protected_requirement_met must be boolean or null")
    return value


def _world_map(
    opt: Mapping[str, Any], key: str, slope_k: str, int_k: str, worlds: Sequence[WorldState]
) -> Dict[str, float]:
    if opt.get(key):
        return {str(k): float(v) for k, v in dict(opt[key]).items()}
    if opt.get(slope_k) is not None:
        slope, icpt = float(opt[slope_k]), float(opt.get(int_k, 0.0))
        return {w.id: icpt + slope * w.value for w in worlds}
    return {}


def evaluate_decision_policy_from_dict(payload: Mapping[str, Any]) -> DecisionPolicyResult:
    """Parse a JSON decision payload and evaluate the optimal decision policy."""
    try:
        worlds = resolve_worlds_payload(payload)
    except ValueError as exc:
        raise DecisionError(str(exc)) from exc
    options = [
        DecisionOption(
            id=str(o["id"]),
            label=str(o.get("label", o["id"])),
            upfront_cost_currency=float(o.get("upfront_cost_currency", 0.0)),
            financial_payoff_by_world=_world_map(
                o, "financial_payoff_by_world", "payoff_slope", "payoff_intercept", worlds
            ),
            exergy_avoided_by_world=_world_map(
                o,
                "exergy_avoided_by_world",
                "exergy_avoided_slope",
                "exergy_avoided_intercept",
                worlds,
            ),
            guardrails=dict(o.get("guardrails") or {}),
            guardrails_by_world={
                str(w): dict(g) for w, g in dict(o.get("guardrails_by_world") or {}).items()
            },
            affected_party=str(o.get("affected_party", "decision_maker")),
            externalities_by_world=o.get("externalities_by_world") or {},
            is_safe_fallback=o.get("is_safe_fallback") is True,
            description=str(o.get("description", "")),
        )
        for o in payload["options"]
    ]
    checks = [_parse_channel(c, worlds) for c in (payload.get("checks") or ())]
    cur_raw = payload.get("current_channel")
    cur = _parse_channel(cur_raw, worlds) if isinstance(cur_raw, Mapping) else None
    return evaluate_decision_policy(
        case_id=str(payload.get("case_id", "decision-case")),
        title=str(payload.get("title", "Real-value decision evaluation")),
        worlds=worlds,
        options=options,
        checks=checks,
        current_channel=cur,
        currency=str(payload.get("currency", "USD")),
        sink_c=float(payload.get("sink_c", 20.0)),
        horizon_label=str(payload.get("horizon_label", "project")),
        current_fidelity=str(payload.get("current_fidelity", "F0")),
        verified_fidelity=str(payload.get("verified_fidelity", "F2")),
        case_guardrails=payload.get("case_guardrails"),
    )


def evaluate_decision_policy_response(payload: Mapping[str, Any]) -> Dict[str, Any]:
    from ._decision_record import policy_record

    result = evaluate_decision_policy_from_dict(payload).to_dict()
    return {
        "decision_record": policy_record(result, payload.get("case_guardrails")),
        **result,
        "break_even_sensitivity": compute_decision_break_even(result),
    }


def allocate_decision_portfolio_from_dict(
    payload: Mapping[str, Any], *, include_decision_record: bool = False
) -> Dict[str, Any]:
    """Parse a JSON portfolio of decision cases and allocate capital optimally."""
    projects = [evaluate_decision_policy_from_dict(item) for item in payload["projects"]]
    periods = payload.get("periods")
    if periods:
        result = allocate_phased_decision_portfolio(
            projects,
            periods,
            capital_basis=str(payload.get("capital_basis", "expected")),
            work_budget_units=int(payload.get("work_budget_units", 50_000)),
            optimizer=str(payload.get("optimizer", "exact_mckp")),
            discount_rate=float(payload.get("discount_rate", 0.0)),
        )
    else:
        budget = payload.get("budget_currency")
        max_proj = payload.get("max_projects")
        result = allocate_decision_portfolio(
            projects,
            budget_currency=None if budget is None else float(budget),
            max_projects=None if max_proj is None else int(max_proj),
            capital_basis=str(payload.get("capital_basis", "expected")),
            work_budget_units=int(payload.get("work_budget_units", 50_000)),
            optimizer=str(payload.get("optimizer", "exact_mckp")),
        )
    if not include_decision_record:
        return result
    from ._decision_record import portfolio_record

    cases = (
        (project.case_id, item.get("case_guardrails"), project.disqualified_options)
        for item, project in zip(payload["projects"], projects)
    )
    return {"decision_record": portfolio_record(result, cases), **result}
