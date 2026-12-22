"""Core action & channel policy evaluator for evaluate_case and allocate_portfolio."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence, Tuple

from ._decision_intervals import (
    action_world_decision_capture,
    expected_action_financials,
    select_dominant_item,
)
from ._decision_limits import (
    evaluate_action_limits,
    expand_channel_branches,
    worst_breach_report,
)
from .channels import CompiledChannel
from .model import ValidationError, ValueVector
from .model_case import Action, Case

_EPS = 1e-12


def eval_actions_on_posterior(
    case: Case,
    posterior: Mapping[str, float],
    case_limits: Mapping[str, str],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Partition actions into admissible vs limit-disqualified under posterior."""
    admissible: List[Dict[str, Any]] = []
    disqualified: List[Dict[str, Any]] = []
    for act in case.actions:
        ok, reasons, brep = evaluate_action_limits(act, posterior, case_limits, case.limit_policies)
        fin = expected_action_financials(act, posterior, case.decision_party)
        if not ok:
            disqualified.append({"action_id": act.id, "label": act.label, "reasons": reasons})
            continue
        admissible.append(
            {
                "id": act.id,
                "action": act,
                "label": act.label,
                "is_baseline": act.is_baseline,
                "capital": act.capital,
                "breach_report": brep,
                **fin,
            }
        )
    return admissible, disqualified


def _eval_one_channel(
    case: Case,
    posterior: Mapping[str, float],
    case_limits: Mapping[str, str],
    comp: CompiledChannel,
    blind_net_lo: float,
    blind_net_hi: float,
) -> Dict[str, Any]:
    if comp.channel.cost.currency != case.currency and comp.channel.cost.amount > 0.0:
        raise ValidationError(
            f"channel {comp.channel.id!r} cost currency {comp.channel.cost.currency!r} "
            f"does not match case currency {case.currency!r}"
        )
    branches = expand_channel_branches(comp, posterior, case_limits)
    playbook: List[Dict[str, Any]] = []
    all_ok = True
    any_indet = False
    exp_net_lo = -comp.channel.cost.amount
    exp_net_hi = -comp.channel.cost.amount
    exp_cap = comp.channel.cost.amount
    peak_cap = comp.channel.cost.amount
    branch_reports: List[Mapping[str, Mapping[str, float]]] = []
    weighted_vecs: List[Tuple[float, ValueVector]] = []
    world_net_low: Dict[str, float] = {w.id: -comp.channel.cost.amount for w in case.worlds}

    for sig, p_sig, post, b_limits, p_branch_given_w in branches:
        adm_b, _disq_b = eval_actions_on_posterior(case, post, b_limits)
        win_b, iv_st, iv_det = select_dominant_item(adm_b)
        if win_b is None:
            if iv_st == "indeterminate":
                any_indet = True
            else:
                all_ok = False
            playbook.append(
                {"signal": sig, "probability": round(p_sig, 12), "status": iv_st, "detail": iv_det}
            )
            continue
        act: Action = win_b["action"]
        exp_net_lo += p_sig * float(win_b["net_low"])
        exp_net_hi += p_sig * float(win_b["net_high"])
        exp_cap += p_sig * act.capital
        peak_cap = max(peak_cap, comp.channel.cost.amount + act.capital)
        branch_reports.append(win_b["breach_report"])
        for wid, pw in post.items():
            if pw > _EPS:
                for vec in act.outcomes_by_world.get(wid, ()):
                    weighted_vecs.append((p_sig * pw, vec))
                q = action_world_decision_capture(act, wid, case.decision_party)
                world_net_low[wid] += p_branch_given_w.get(wid, 0.0) * (q.low - act.capital)
        playbook.append(
            {
                "signal": sig,
                "probability": round(p_sig, 12),
                "action_id": act.id,
                "action_label": act.label,
                "expected_net_low": win_b["net_low"],
                "expected_net_high": win_b["net_high"],
                "capital": act.capital,
                "breach_report": win_b["breach_report"],
            }
        )
    ch_ok = all_ok and not any_indet
    return {
        "id": comp.channel.id,
        "channel_id": comp.channel.id,
        "admissible": ch_ok,
        "indeterminate_branch": any_indet,
        "cost_amount": comp.channel.cost.amount,
        "expected_capital": round(exp_cap, 12),
        "peak_capital": round(peak_cap, 12),
        "net_low": round(exp_net_lo, 12),
        "net_high": round(exp_net_hi, 12),
        "is_interval": abs(exp_net_hi - exp_net_lo) > _EPS,
        "net_gain_over_blind_low": round(exp_net_lo - blind_net_hi, 12),
        "net_gain_over_blind_high": round(exp_net_hi - blind_net_lo, 12),
        "breach_report": worst_breach_report(branch_reports),
        "playbook": playbook,
        "weighted_vectors": weighted_vecs,
        "world_net_low": world_net_low,
    }


def _empty_result(
    verdict: str,
    interval_status: str,
    interval_detail: Dict[str, Any],
    blind_win: Any,
    disq_blind: List[Dict[str, Any]],
    channel_evals: List[Dict[str, Any]],
    net_lo: float = 0.0,
    net_hi: float = 0.0,
) -> Dict[str, Any]:
    return {
        "verdict": verdict,
        "interval_status": interval_status,
        "interval_detail": interval_detail,
        "recommended_action_id": None,
        "recommended_channel_id": None,
        "expected_net_low": net_lo,
        "expected_net_high": net_hi,
        "expected_capital": 0.0,
        "peak_capital": 0.0,
        "blind_win": blind_win,
        "admissible_blind": [],
        "disqualified": disq_blind,
        "channel_evals": channel_evals,
        "breach_report": {},
        "weighted_vectors": [],
        "extra_costs": [],
        "chosen_channel": None,
    }


def eval_case_core(
    case: Case,
    posterior: Mapping[str, float],
    case_limits: Mapping[str, str],
    compiled_candidates: Sequence[CompiledChannel],
) -> Dict[str, Any]:
    """Evaluate all blind actions and candidate channels and select the dominant verdict."""
    adm_blind, disq_blind = eval_actions_on_posterior(case, posterior, case_limits)
    blind_win, blind_iv_status, blind_iv_detail = select_dominant_item(adm_blind)
    blind_net_lo = float(blind_win["net_low"]) if blind_win else 0.0
    blind_net_hi = float(blind_win["net_high"]) if blind_win else 0.0

    channel_evals = [
        _eval_one_channel(case, posterior, case_limits, comp, blind_net_lo, blind_net_hi)
        for comp in compiled_candidates
    ]

    if blind_iv_status == "indeterminate" or any(c["indeterminate_branch"] for c in channel_evals):
        out = _empty_result(
            "indeterminate_interval",
            "indeterminate",
            blind_iv_detail,
            blind_win,
            disq_blind,
            channel_evals,
            blind_net_lo,
            blind_net_hi,
        )
        out["admissible_blind"] = adm_blind
        return out

    pool: List[Dict[str, Any]] = []
    if blind_win is not None:
        pool.append(
            {
                "id": f"act:{blind_win['id']}",
                "kind": "blind",
                "target": blind_win,
                "net_low": blind_win["net_low"],
                "net_high": blind_win["net_high"],
                "is_interval": blind_win["is_interval"],
                "capital": blind_win["capital"],
            }
        )
    for cev in channel_evals:
        if cev["admissible"]:
            pool.append(
                {
                    "id": f"check:{cev['channel_id']}",
                    "kind": "channel",
                    "target": cev,
                    "net_low": cev["net_low"],
                    "net_high": cev["net_high"],
                    "is_interval": cev["is_interval"],
                    "capital": cev["expected_capital"],
                }
            )

    overall, ov_status, ov_detail = select_dominant_item(pool)
    if overall is None:
        verdict = "indeterminate_interval" if ov_status == "indeterminate" else "blocked_by_limit"
        out = _empty_result(verdict, ov_status, ov_detail, blind_win, disq_blind, channel_evals)
        out["admissible_blind"] = adm_blind
        return out

    if overall["kind"] == "channel":
        cev = overall["target"]
        if blind_win is None or float(cev["net_low"]) > float(blind_win["net_high"]) + _EPS:
            return {
                "verdict": "upgrade_channel",
                "interval_status": ov_status,
                "interval_detail": ov_detail,
                "recommended_action_id": None,
                "recommended_channel_id": cev["channel_id"],
                "expected_net_low": cev["net_low"],
                "expected_net_high": cev["net_high"],
                "expected_capital": cev["expected_capital"],
                "peak_capital": cev["peak_capital"],
                "blind_win": blind_win,
                "admissible_blind": adm_blind,
                "disqualified": disq_blind,
                "channel_evals": channel_evals,
                "breach_report": cev["breach_report"],
                "weighted_vectors": cev["weighted_vectors"],
                "extra_costs": [
                    (
                        case.decision_party,
                        cev["expected_capital"],
                        case.currency,
                        "capital_and_channel_cost",
                    )
                ],
                "chosen_channel": cev,
            }
        overall = {"kind": "blind", "target": blind_win}

    bwin = overall["target"]
    act = bwin["action"]
    is_wait = act.is_baseline or (act.capital == 0.0 and float(bwin["net_low"]) <= _EPS)
    wvecs = [
        (posterior[wid], vec)
        for wid in posterior
        if posterior[wid] > _EPS
        for vec in act.outcomes_by_world.get(wid, ())
    ]
    return {
        "verdict": "do_not_commit" if is_wait else "commit_now",
        "interval_status": ov_status,
        "interval_detail": ov_detail,
        "recommended_action_id": act.id,
        "recommended_channel_id": None,
        "expected_net_low": bwin["net_low"],
        "expected_net_high": bwin["net_high"],
        "expected_capital": act.capital,
        "peak_capital": act.capital,
        "blind_win": bwin,
        "admissible_blind": adm_blind,
        "disqualified": disq_blind,
        "channel_evals": channel_evals,
        "breach_report": bwin["breach_report"],
        "weighted_vectors": wvecs,
        "extra_costs": [(case.decision_party, act.capital, case.currency, "capital_outlay")],
        "chosen_channel": None,
    }
