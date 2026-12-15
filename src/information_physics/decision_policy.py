"""Closed-loop multi-action Decision Policy Engine under uncertainty and guardrails.

Turns predicted outcomes across uncertain physical/economic worlds (from an engineer,
financial model, Exergy Lab Layers 2-4, or an external simulator) plus named
non-compensatory guardrails and optional verification checks into ONE clear verdict
before committing capital: ``act_now``, ``check_first`` (with exact signal-by-signal
contingency playbook), ``do_not_act``, or ``blocked_by_guardrail``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from ._decision_core import (
    _EPS,
    DecisionError,
    DecisionOption,
    best_admissible_on_posterior,
    evaluate_channel_policy,
    expected_option_metrics,
    normalize_prior,
    option_block_reasons,
    perfect_information_benchmark,
)
from .accounts import RealValueAccount
from .channels import ObservationChannel, blind_channel
from .identification import WorldState


@dataclass(frozen=True)
class DecisionPolicyResult:
    """Complete closed-loop decision evaluation, contingency playbook, and accounts."""

    case_id: str
    title: str
    currency: str
    horizon_label: str
    sink_c: float
    verdict: str
    summary: str
    recommended_option_id: Optional[str]
    recommended_check_id: Optional[str]
    recommended_playbook: Tuple[Dict[str, Any], ...]
    expected_net_currency: float
    expected_capital_currency: float
    peak_capital_currency: float
    expected_exergy_avoided_mwh_ex: float
    expected_entropy_avoided_mj_per_k: float
    blind_decision: Dict[str, Any]
    perfect_information: Dict[str, Any]
    option_evaluations: Tuple[Dict[str, Any], ...]
    check_evaluations: Tuple[Dict[str, Any], ...]
    disqualified_options: Tuple[Dict[str, Any], ...]
    accounts: Tuple[RealValueAccount, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "title": self.title,
            "currency": self.currency,
            "horizon_label": self.horizon_label,
            "sink_c": self.sink_c,
            "verdict": self.verdict,
            "summary": self.summary,
            "recommended_option_id": self.recommended_option_id,
            "recommended_check_id": self.recommended_check_id,
            "recommended_playbook": [dict(r) for r in self.recommended_playbook],
            "expected_net_currency": self.expected_net_currency,
            "expected_capital_currency": self.expected_capital_currency,
            "peak_capital_currency": self.peak_capital_currency,
            "expected_exergy_avoided_mwh_ex": self.expected_exergy_avoided_mwh_ex,
            "expected_entropy_avoided_mj_per_k": self.expected_entropy_avoided_mj_per_k,
            "blind_decision": dict(self.blind_decision),
            "perfect_information": dict(self.perfect_information),
            "option_evaluations": [dict(r) for r in self.option_evaluations],
            "check_evaluations": [dict(r) for r in self.check_evaluations],
            "disqualified_options": [dict(r) for r in self.disqualified_options],
            "accounts": [acc.to_dict() for acc in self.accounts],
        }


def evaluate_decision_policy(
    *,
    case_id: str,
    title: str,
    worlds: Sequence[WorldState],
    options: Sequence[DecisionOption],
    checks: Sequence[ObservationChannel] = (),
    current_channel: Optional[ObservationChannel] = None,
    currency: str = "USD",
    sink_c: float = 20.0,
    horizon_label: str = "project",
    current_fidelity: str = "F0",
    verified_fidelity: str = "F2",
    case_guardrails: Optional[Mapping[str, Optional[bool]]] = None,
) -> DecisionPolicyResult:
    """Evaluate competing real-world actions and optional checks before spending capital."""
    from ._decision_io import build_decision_accounts, summarize_verdict

    if not worlds:
        raise DecisionError("at least one world is required")
    if not options:
        raise DecisionError("at least one decision option is required")
    if len({o.id for o in options}) != len(options):
        raise DecisionError("decision options must have unique ids")

    world_index = {w.id: w for w in worlds}
    prior = normalize_prior(worlds)
    c_guards = dict(case_guardrails or {})
    cur = current_channel or blind_channel([w.id for w in worlds], id="F0_current_knowledge")

    blind_opt, blind_m, blind_blocked = best_admissible_on_posterior(
        options, prior, world_index, c_guards, sink_c
    )
    blind_net = blind_m["net_currency"] if blind_m is not None else 0.0
    blind_mwh = blind_m["exergy_avoided_mwh_ex"] if blind_m is not None else 0.0
    blind_ent = blind_m["entropy_avoided_mj_per_k"] if blind_m is not None else 0.0
    blind_cap = blind_opt.upfront_cost_currency if blind_opt is not None else 0.0

    opt_evals: List[Dict[str, Any]] = []
    prior_support = sorted(w for w, p in prior.items() if p > 0.0)
    for opt in options:
        reasons = option_block_reasons(opt, prior_support, world_index, c_guards)
        m = expected_option_metrics(opt, prior, sink_c)
        opt_evals.append(
            {
                "option_id": opt.id,
                "label": opt.label,
                "affected_party": opt.affected_party,
                "upfront_cost_currency": opt.upfront_cost_currency,
                "is_safe_fallback": opt.is_safe_fallback,
                "admissible_now": not reasons,
                "blocked_reasons": reasons,
                "expected_gross_currency": m["gross_currency"],
                "expected_net_currency": m["net_currency"],
                "downside_net_currency": m["downside_net_currency"],
                "upside_net_currency": m["upside_net_currency"],
                "expected_exergy_avoided_mwh_ex": m["exergy_avoided_mwh_ex"],
                "expected_entropy_avoided_mj_per_k": m["entropy_avoided_mj_per_k"],
                "roi_multiple": (
                    m["gross_currency"] / opt.upfront_cost_currency
                    if opt.upfront_cost_currency > _EPS
                    else None
                ),
            }
        )
    opt_evals.sort(
        key=lambda r: (0 if r["admissible_now"] else 1, -r["expected_net_currency"], r["option_id"])
    )

    pi_info = perfect_information_benchmark(
        options, prior, world_index, c_guards, sink_c, blind_opt, blind_net, blind_mwh
    )
    evpi_cur = float(pi_info["evpi_currency"])

    cur_pol = evaluate_channel_policy(cur, options, prior, world_index, c_guards, sink_c)
    base_net = (
        float(cur_pol["expected_net_before_check_cost_currency"]) if current_channel else blind_net
    )
    check_evals: List[Dict[str, Any]] = []
    blocked_ids = {b["option_id"] for b in blind_blocked}
    for ch in checks:
        pol = evaluate_channel_policy(ch, options, prior, world_index, c_guards, sink_c)
        gross_gain = pol["expected_net_before_check_cost_currency"] - base_net
        net_gain = pol["expected_net_after_check_cost_currency"] - base_net
        chosen_ids = {r["recommended_option_id"] for r in pol["playbook"]}
        pol.update(
            {
                "gross_gain_over_act_now_currency": gross_gain,
                "net_gain_over_act_now_currency": net_gain,
                "changes_decision": chosen_ids != {blind_opt.id if blind_opt else None},
                "unlocks_previously_blocked_option": bool(chosen_ids & blocked_ids),
                "check_roi_multiple": (
                    gross_gain / ch.cost if ch.cost > _EPS and gross_gain > 0.0 else None
                ),
            }
        )
        check_evals.append(pol)
    check_evals.sort(
        key=lambda r: (
            0 if r["all_signals_admissible"] else 1,
            -r["net_gain_over_act_now_currency"],
            r["check_cost_currency"],
            r["channel_id"],
        )
    )

    best_check = next(
        (
            c
            for c in check_evals
            if c["all_signals_admissible"]
            and (
                c["net_gain_over_act_now_currency"] > _EPS
                or (blind_opt is None and c["expected_net_after_check_cost_currency"] > _EPS)
            )
        ),
        None,
    )

    if best_check is not None:
        verdict = "check_first"
        rec_opt_id, rec_chk_id = None, str(best_check["channel_id"])
        rec_playbook = tuple(best_check["playbook"])
        exp_net = float(best_check["expected_net_after_check_cost_currency"])
        exp_cap = float(best_check["expected_capital_currency"])
        peak_cap = float(best_check["peak_capital_currency"])
        exp_mwh = float(best_check["expected_exergy_avoided_mwh_ex"])
        exp_ent = float(best_check["expected_entropy_avoided_mj_per_k"])
    elif blind_opt is None:
        verdict = "blocked_by_guardrail"
        rec_opt_id, rec_chk_id, rec_playbook = None, None, ()
        exp_net, exp_cap, peak_cap, exp_mwh, exp_ent = 0.0, 0.0, 0.0, 0.0, 0.0
    elif blind_opt.upfront_cost_currency <= _EPS and blind_net <= _EPS:
        verdict = "do_not_act"
        rec_opt_id, rec_chk_id = blind_opt.id, None
        rec_playbook = tuple(cur_pol["playbook"])
        exp_net, exp_cap, peak_cap, exp_mwh, exp_ent = blind_net, 0.0, 0.0, blind_mwh, blind_ent
    else:
        verdict = "act_now"
        rec_opt_id, rec_chk_id = blind_opt.id, None
        rec_playbook = tuple(cur_pol["playbook"])
        exp_net, exp_cap, peak_cap, exp_mwh, exp_ent = (
            blind_net,
            blind_cap,
            blind_cap,
            blind_mwh,
            blind_ent,
        )

    summary = summarize_verdict(
        verdict=verdict,
        currency=currency,
        blind_opt=blind_opt,
        best_check=best_check,
        exp_net=exp_net,
        exp_mwh=exp_mwh,
        evpi_cur=evpi_cur,
    )
    accounts = build_decision_accounts(
        case_id=case_id,
        title=title,
        currency=currency,
        horizon_label=horizon_label,
        verdict=verdict,
        current_fidelity=current_fidelity,
        verified_fidelity=verified_fidelity,
        options=options,
        prior=prior,
        blind_opt=blind_opt,
        best_check=best_check,
        exp_net=exp_net,
        exp_mwh=exp_mwh,
        exp_ent=exp_ent,
        case_guardrails=c_guards,
    )
    return DecisionPolicyResult(
        case_id=case_id,
        title=title,
        currency=currency,
        horizon_label=horizon_label,
        sink_c=float(sink_c),
        verdict=verdict,
        summary=summary,
        recommended_option_id=rec_opt_id,
        recommended_check_id=rec_chk_id,
        recommended_playbook=rec_playbook,
        expected_net_currency=exp_net,
        expected_capital_currency=exp_cap,
        peak_capital_currency=peak_cap,
        expected_exergy_avoided_mwh_ex=exp_mwh,
        expected_entropy_avoided_mj_per_k=exp_ent,
        blind_decision={
            "recommended_option_id": blind_opt.id if blind_opt else None,
            "recommended_option_label": blind_opt.label if blind_opt else None,
            "expected_net_currency": blind_net,
            "downside_net_currency": blind_m["downside_net_currency"] if blind_m else 0.0,
            "expected_capital_currency": blind_cap,
            "expected_exergy_avoided_mwh_ex": blind_mwh,
            "expected_entropy_avoided_mj_per_k": blind_ent,
        },
        perfect_information=pi_info,
        option_evaluations=tuple(opt_evals),
        check_evaluations=tuple(check_evals),
        disqualified_options=tuple(blind_blocked),
        accounts=tuple(accounts),
    )


__all__ = ["DecisionError", "DecisionOption", "DecisionPolicyResult", "evaluate_decision_policy"]
