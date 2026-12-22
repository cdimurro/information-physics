"""Per-case MCKP option extraction and scalar-capture enforcement for allocate_portfolio."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ._decision_core import eval_case_core
from ._decision_limits import effective_case_limits
from ._mckp import PortfolioOption
from .channels import apply_observations, compile_channel
from .model import ValidationError, ValueVector
from .model_case import Case, normalize_world_prior

_EPS = 1e-12


def assert_scalar_decision_captures(case: Case) -> None:
    """Reject interval decision_party capture amounts in allocate_portfolio."""
    for act in case.actions:
        for wid, vecs in act.outcomes_by_world.items():
            for vec in vecs:
                if (
                    vec.party == case.decision_party
                    and vec.kind == "change"
                    and vec.capture is not None
                    and vec.capture.amount.low < vec.capture.amount.high - _EPS
                ):
                    raise ValidationError(
                        f"allocate_portfolio requires scalar decision_party capture amounts; "
                        f"case {case.id!r} action {act.id!r} world {wid!r} has interval "
                        f"[{vec.capture.amount.low}, {vec.capture.amount.high}]"
                    )


def extract_case_options(
    idx: int,
    case: Case,
    capital_basis: str,
) -> Tuple[List[PortfolioOption], Optional[Dict[str, Any]], Dict[str, Any]]:
    """Evaluate one Case and return (mckp_options, quarantine_row_or_none, case_record)."""
    assert_scalar_decision_captures(case)
    prior = normalize_world_prior(case.worlds)
    cur_comp = compile_channel(case.current_channel, case.worlds)
    cand_comps = [compile_channel(ch, case.worlds) for ch in case.candidate_channels]
    compiled_map = {cur_comp.channel.id: cur_comp, **{c.channel.id: c for c in cand_comps}}
    posterior, _trace = apply_observations(prior, case.observations, compiled_map)
    eff_limits = effective_case_limits(case)
    core = eval_case_core(case, posterior, eff_limits, cand_comps)

    lp_dict = {k: v.to_dict() for k, v in case.limit_policies.items()}
    case_rec = {
        "case_id": case.id,
        "case_limits": [{"name": k, "status": v} for k, v in sorted(eff_limits.items())],
        "nonzero_limit_policies": {
            k: {
                "max_breach_probability": v["max_breach_probability"],
                "posterior_breach_probability": core["breach_report"]
                .get(k, {})
                .get("posterior_breach_probability"),
            }
            for k, v in sorted(lp_dict.items())
            if float(v.get("max_breach_probability", 0.0)) > 0.0
        },
        "excluded_actions_now": [
            {"action_id": d["action_id"], "reasons": list(d["reasons"])}
            for d in core["disqualified"]
        ],
    }
    if case.assumptions:
        case_rec["assumptions"] = list(case.assumptions)

    if core["verdict"] == "blocked_by_limit":
        quarantine = {
            "case_id": case.id,
            "title": case.title,
            "verdict": "blocked_by_limit",
            "case_limits": eff_limits,
            "disqualified_actions": core["disqualified"],
        }
        return [], quarantine, case_rec

    base_candidates = [a for a in core["admissible_blind"] if a["is_baseline"]]
    baseline_net = max((float(a["net_low"]) for a in base_candidates), default=0.0)

    opts: List[PortfolioOption] = []
    for item in core["admissible_blind"]:
        if item["is_baseline"]:
            continue
        act = item["action"]
        inc_net = float(item["net_low"]) - baseline_net
        if inc_net <= _EPS:
            continue
        wvecs: List[Tuple[float, ValueVector]] = [
            (posterior[wid], vec)
            for wid in posterior
            if posterior[wid] > _EPS
            for vec in act.outcomes_by_world.get(wid, ())
        ]
        opts.append(
            PortfolioOption(
                case_idx=idx,
                case_id=case.id,
                title=case.title,
                mode="commit_now",
                target_id=act.id,
                cost=act.capital,
                expected_capital=act.capital,
                peak_capital=act.capital,
                net_value=inc_net,
                baseline_net=baseline_net,
                detail={
                    "expected_net_currency": round(float(item["net_low"]), 12),
                    "incremental_net_currency": round(inc_net, 12),
                    "weighted_vectors": wvecs,
                    "extra_costs": [
                        (case.decision_party, act.capital, case.currency, "capital_outlay")
                    ],
                    "case_limits": eff_limits,
                    "breach_report": item["breach_report"],
                },
            )
        )

    for cev in core["channel_evals"]:
        if not cev["admissible"]:
            continue
        inc_net = float(cev["net_low"]) - baseline_net
        if inc_net <= _EPS:
            continue
        cost = (
            float(cev["expected_capital"])
            if capital_basis == "expected"
            else float(cev["peak_capital"])
        )
        opts.append(
            PortfolioOption(
                case_idx=idx,
                case_id=case.id,
                title=case.title,
                mode="upgrade_channel",
                target_id=str(cev["channel_id"]),
                cost=cost,
                expected_capital=float(cev["expected_capital"]),
                peak_capital=float(cev["peak_capital"]),
                net_value=inc_net,
                baseline_net=baseline_net,
                detail={
                    "expected_net_currency": round(float(cev["net_low"]), 12),
                    "incremental_net_currency": round(inc_net, 12),
                    "signal_playbook": cev["playbook"],
                    "weighted_vectors": cev["weighted_vectors"],
                    "extra_costs": [
                        (
                            case.decision_party,
                            float(cev["expected_capital"]),
                            case.currency,
                            "capital_and_channel_cost",
                        )
                    ],
                    "case_limits": eff_limits,
                    "breach_report": cev["breach_report"],
                },
            )
        )
    non_base_count = sum(1 for a in case.actions if not a.is_baseline)
    case_limit_blocked = any(st != "pass" for st in eff_limits.values())
    if (
        not opts
        and core["disqualified"]
        and (case_limit_blocked or len(core["disqualified"]) >= non_base_count)
    ):
        quarantine = {
            "case_id": case.id,
            "title": case.title,
            "verdict": "blocked_by_limit",
            "case_limits": eff_limits,
            "disqualified_actions": core["disqualified"],
        }
        return [], quarantine, case_rec
    return opts, None, case_rec
