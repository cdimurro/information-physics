"""Tool 2 (evaluate_case): Unified Bayesian commitment gate, Two-Ledger, and robustness."""

from __future__ import annotations

from typing import Any, Dict, Mapping

from ._case_parse import parse_case
from ._decision_core import eval_actions_on_posterior, eval_case_core
from ._decision_intervals import action_world_decision_capture, aggregate_two_ledger
from ._decision_limits import effective_case_limits, evaluate_action_limits
from .channels import apply_observations, compile_channel, dpi_projection
from .decision_record import build_case_decision_record
from .evidence import analyze_blind_pairs
from .model_case import normalize_world_prior
from .robustness import (
    compute_channel_cost_ceilings,
    compute_minimax_regret,
    compute_value_if_passed,
)


def evaluate_case(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Run the unified v1.1 Information Physics commitment gate on one Case."""
    case = parse_case(payload)
    prior = normalize_world_prior(case.worlds)
    cur_comp = compile_channel(case.current_channel, case.worlds)
    cand_comps = [compile_channel(ch, case.worlds) for ch in case.candidate_channels]
    compiled_map = {cur_comp.channel.id: cur_comp, **{c.channel.id: c for c in cand_comps}}

    posterior, obs_trace = apply_observations(prior, case.observations, compiled_map)
    eff_limits = effective_case_limits(case)
    core = eval_case_core(case, posterior, eff_limits, cand_comps)

    # EVPI & best-per-world benchmark for regret.
    best_by_world: Dict[str, float] = {}
    evpi_gross_lo = 0.0
    for w in case.worlds:
        pw = posterior[w.id]
        adm_w, _ = eval_actions_on_posterior(case, {w.id: 1.0}, eff_limits)
        best_by_world[w.id] = max((float(a["net_high"]) for a in adm_w), default=0.0)
        evpi_gross_lo += pw * max((float(a["net_low"]) for a in adm_w), default=0.0)
    blind_base = float(core["blind_win"]["net_low"]) if core["blind_win"] else 0.0
    evpi_currency = round(max(0.0, evpi_gross_lo - blind_base), 12)

    # Blindness audit under current_channel.
    breach_any = {
        w.id: any(
            not evaluate_action_limits(a, {w.id: 1.0}, eff_limits, case.limit_policies)[0]
            for a in case.actions
            if not a.is_baseline
        )
        for w in case.worlds
    }
    max_tol = max((lp.max_breach_probability for lp in case.limit_policies.values()), default=0.0)
    hid_pairs, ins_pairs = analyze_blind_pairs(
        cur_comp, posterior, breach_flags=breach_any, max_breach_prob=max_tol
    )
    focus_w = next((w.id for w in case.worlds if breach_any[w.id]), case.worlds[0].id)
    dpi = dpi_projection({focus_w: 1.0}, posterior, cur_comp)

    # Minimax regret & value_if_passed.
    blind_w_low = None
    if core["blind_win"] is not None:
        b_act = core["blind_win"]["action"]
        blind_w_low = {
            w.id: action_world_decision_capture(b_act, w.id, case.decision_party).low
            - b_act.capital
            for w in case.worlds
        }
    regret = compute_minimax_regret(
        best_by_world_net_high=best_by_world,
        blind_world_net_low=blind_w_low,
        channel_world_net_low=(
            core["chosen_channel"]["world_net_low"] if core["chosen_channel"] else None
        ),
    )
    vip = compute_value_if_passed(
        case,
        float(core["expected_net_low"]),
        eff_limits,
        lambda hyp: eval_case_core(case, posterior, hyp, cand_comps),
    )

    two_ledger = aggregate_two_ledger(
        core["weighted_vectors"], case_limits=eff_limits, extra_costs=core["extra_costs"]
    )
    lp_dict = {k: v.to_dict() for k, v in case.limit_policies.items()}
    dec_record = build_case_decision_record(
        case_id=case.id,
        verdict=core["verdict"],
        recommended_action_id=core["recommended_action_id"],
        recommended_channel_id=core["recommended_channel_id"],
        case_limits=eff_limits,
        disqualified=core["disqualified"],
        limit_policies=lp_dict,
        breach_report=core["breach_report"],
        assumptions=case.assumptions,
    )

    clean_channels = [
        {k: v for k, v in cev.items() if k not in ("weighted_vectors", "world_net_low", "id")}
        for cev in core["channel_evals"]
    ]
    return {
        "case_id": case.id,
        "title": case.title,
        "currency": case.currency,
        "horizon": case.horizon,
        "decision_party": case.decision_party,
        "verdict": core["verdict"],
        "interval_status": core["interval_status"],
        "interval_detail": core["interval_detail"],
        "recommended_action_id": core["recommended_action_id"],
        "recommended_channel_id": core["recommended_channel_id"],
        "prior": {k: round(v, 12) for k, v in sorted(prior.items())},
        "posterior_worlds": {k: round(v, 12) for k, v in sorted(posterior.items())},
        "observation_trace": obs_trace,
        "effective_case_limits": eff_limits,
        "limit_policies": lp_dict,
        "blindness_audit": {
            "current_channel_id": cur_comp.channel.id,
            "completely_hidden_pairs": hid_pairs,
            "insufficiently_separated_pairs": ins_pairs,
            "hidden_bits": dpi["hidden_bits"],
            "evpi_currency": evpi_currency,
        },
        "recommendation": {
            "expected_net_low": core["expected_net_low"],
            "expected_net_high": core["expected_net_high"],
            "expected_capital": core["expected_capital"],
            "peak_capital": core["peak_capital"],
            "breach_report": core["breach_report"],
            "signal_playbook": (
                core["chosen_channel"]["playbook"] if core["chosen_channel"] else []
            ),
            "disqualified_actions": core["disqualified"],
        },
        "channel_evaluations": clean_channels,
        "two_ledger_accounts": two_ledger,
        "robustness": {
            "channel_cost_ceilings": compute_channel_cost_ceilings(clean_channels),
            "minimax_regret": regret,
            "value_if_passed": vip,
        },
        "decision_record": dec_record,
    }
