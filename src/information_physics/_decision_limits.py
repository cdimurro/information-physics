"""Non-compensatory limit evaluation with explicit per-limit breach probability ceilings."""

from __future__ import annotations

from typing import Dict, List, Mapping, Sequence, Tuple

from .channels import CompiledChannel
from .model import CaseLimitResolution
from .model_case import Action, Case, LimitPolicy

_EPS = 1e-12


def effective_case_limits(case: Case) -> Dict[str, str]:
    """Apply explicit limit_verifications onto case_limits."""
    eff = dict(case.case_limits)
    for lv in case.limit_verifications:
        eff[lv.limit] = lv.status
    return dict(sorted(eff.items()))


def action_world_limits(action: Action, world_id: str) -> Dict[str, str]:
    """Collect all limits declared on (action, world) across limits_by_world & ValueVectors."""
    combined: Dict[str, str] = dict(action.limits_by_world.get(world_id, {}))
    for vec in action.outcomes_by_world.get(world_id, ()):
        for lname, status in vec.limits.items():
            prev = combined.get(lname)
            if prev is None:
                combined[lname] = status
            elif prev == "breach" or status == "breach":
                combined[lname] = "breach"
            elif prev == "unverified" or status == "unverified":
                combined[lname] = "unverified"
    return combined


def _declared_limit_names(action: Action) -> List[str]:
    worlds = set(action.limits_by_world) | set(action.outcomes_by_world)
    return sorted({name for wid in worlds for name in action_world_limits(action, wid)})


def evaluate_action_limits(
    action: Action,
    posterior: Mapping[str, float],
    case_limits: Mapping[str, str],
    limit_policies: Mapping[str, LimitPolicy],
) -> Tuple[bool, List[str], Dict[str, Dict[str, float]]]:
    """Check non-compensatory limits under posterior P(.|signal).

    Returns (admissible, block_reasons, breach_report).
    """
    reasons: List[str] = []
    breach_report: Dict[str, Dict[str, float]] = {}

    if not action.is_baseline:
        for lname, status in sorted(case_limits.items()):
            if status != "pass":
                reasons.append(f"case limit {lname!r} is {status}")

    for lname, status in sorted(action.limits.items()):
        if status != "pass":
            reasons.append(f"action limit {lname!r} is {status}")

    support = [w for w, p in sorted(posterior.items()) if p > _EPS]
    world_limits = {wid: action_world_limits(action, wid) for wid in support}
    for lname in _declared_limit_names(action):
        policy = limit_policies.get(lname, LimitPolicy(0.0))
        tol = policy.max_breach_probability
        # A world that says nothing is not a pass unless the action or case already says so.
        covered = "pass" in (action.limits.get(lname), case_limits.get(lname))
        unstated = [w for w in support if lname not in world_limits[w] and not covered]
        unverified_worlds = [w for w in support if world_limits[w].get(lname) == "unverified"]
        breach_w = [w for w in support if world_limits[w].get(lname) == "breach"]
        p_breach = sum((posterior[w] for w in breach_w), 0.0)
        breach_report[lname] = {
            "posterior_breach_probability": round(p_breach, 12),
            "max_breach_probability": tol,
        }
        if unverified_worlds:
            reasons.append(f"limit {lname!r} is unverified in possible worlds {unverified_worlds}")
        if unstated:
            reasons.append(
                f"limit {lname!r} is not stated for possible worlds {unstated}, "
                "so it counts as unverified"
            )
        if not (unverified_worlds or unstated) and p_breach > tol + _EPS:
            if tol == 0.0:
                reasons.append(
                    f"limit {lname!r} breached in possible worlds {breach_w} "
                    f"(posterior_breach_prob={p_breach:.6g}, max_allowed=0)"
                )
            else:
                reasons.append(
                    f"limit {lname!r} posterior_breach_prob={p_breach:.6g} "
                    f"exceeds max_breach_probability={tol:.6g}"
                )

    return (not reasons), reasons, breach_report


def expand_channel_branches(
    compiled: CompiledChannel,
    prior: Mapping[str, float],
    base_case_limits: Mapping[str, str],
) -> List[Tuple[str, float, Dict[str, float], Dict[str, str], Dict[str, float]]]:
    """Expand a channel into (signal_label, prob, posterior, branch_case_limits, p_branch_given_w).

    Handles both world observation signals and any opt-in ``resolves_case_limits``
    declared on the channel. Unrelated channels leave ``base_case_limits`` untouched.
    """
    world_branches = compiled.signal_law_and_posteriors(prior)
    # A check settles an open question only; a recorded pass or breach stands.
    resolutions: List[CaseLimitResolution] = [
        res
        for name, res in sorted(compiled.channel.resolves_case_limits.items())
        if base_case_limits.get(name) == "unverified"
    ]
    if not resolutions:
        return [
            (
                sig,
                p_sig,
                post,
                dict(base_case_limits),
                {wid: compiled.matrix[wid].get(sig, 0.0) for wid in prior},
            )
            for sig, p_sig, post in world_branches
        ]

    limit_combos: List[Tuple[List[str], float, Dict[str, str]]] = [
        ([], 1.0, dict(base_case_limits))
    ]
    for res in resolutions:
        next_combos: List[Tuple[List[str], float, Dict[str, str]]] = []
        for labels, prob, lims in limit_combos:
            if res.pass_probability > 0.0:
                l_pass = dict(lims)
                l_pass[res.limit] = "pass"
                next_combos.append(
                    (labels + [res.pass_signal], prob * res.pass_probability, l_pass)
                )
            p_fail = 1.0 - res.pass_probability
            if p_fail > 0.0:
                l_fail = dict(lims)
                l_fail[res.limit] = "breach"
                next_combos.append((labels + [res.breach_signal], prob * p_fail, l_fail))
        limit_combos = next_combos

    is_blind_world = len(world_branches) == 1 and compiled.channel.observes.get("mode") == "blind"
    out: List[Tuple[str, float, Dict[str, float], Dict[str, str], Dict[str, float]]] = []
    for sig, p_sig, post in world_branches:
        for l_labels, p_lim, lims in limit_combos:
            p_joint = p_sig * p_lim
            if p_joint <= 0.0:
                continue
            label = "+".join(l_labels) if is_blind_world else "+".join([sig, *l_labels])
            cond = {wid: compiled.matrix[wid].get(sig, 0.0) * p_lim for wid in prior}
            out.append((label, p_joint, post, lims, cond))
    return out


def worst_breach_report(
    reports: Sequence[Mapping[str, Mapping[str, float]]],
) -> Dict[str, Dict[str, float]]:
    """Take worst-case posterior_breach_probability per limit across playbook branches."""
    merged: Dict[str, Dict[str, float]] = {}
    for rep in reports:
        for lname, vals in rep.items():
            cur = merged.get(lname)
            if (
                cur is None
                or vals["posterior_breach_probability"] > cur["posterior_breach_probability"]
            ):
                merged[lname] = dict(vals)
    return dict(sorted(merged.items()))
