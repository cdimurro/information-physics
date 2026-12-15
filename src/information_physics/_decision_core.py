"""Core data model and Bayesian posterior action-selection primitives for decisions."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .channels import ObservationChannel
from .exergy_voi import entropy_from_exergy
from .identification import WorldState

_EPS = 1e-12


class DecisionError(ValueError):
    """Raised when decision-policy inputs are malformed or physically invalid."""


@dataclass(frozen=True)
class DecisionOption:
    """One candidate real-world action or intervention across uncertain worlds."""

    id: str
    label: str
    upfront_cost_currency: float = 0.0
    financial_payoff_by_world: Mapping[str, float] = field(default_factory=dict)
    exergy_avoided_by_world: Mapping[str, float] = field(default_factory=dict)
    guardrails: Mapping[str, Optional[bool]] = field(default_factory=dict)
    guardrails_by_world: Mapping[str, Mapping[str, Optional[bool]]] = field(default_factory=dict)
    affected_party: str = "decision_maker"
    externalities_by_world: Mapping[str, Mapping[str, Mapping[str, float]]] = field(
        default_factory=dict
    )
    is_safe_fallback: bool = False
    description: str = ""

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise DecisionError("option id must be non-empty")
        if not math.isfinite(self.upfront_cost_currency) or self.upfront_cost_currency < 0.0:
            raise DecisionError(
                f"upfront_cost_currency must be finite and >= 0, got {self.upfront_cost_currency!r}"
            )
        for wid, val in self.financial_payoff_by_world.items():
            if not math.isfinite(float(val)):
                raise DecisionError(f"non-finite financial payoff for {self.id!r}/{wid!r}")
        for wid, val in self.exergy_avoided_by_world.items():
            if not math.isfinite(float(val)):
                raise DecisionError(f"non-finite exergy avoided for {self.id!r}/{wid!r}")


def normalize_prior(worlds: Sequence[WorldState]) -> Dict[str, float]:
    raw: Dict[str, float] = {}
    for w in worlds:
        if w.id in raw:
            raise DecisionError(f"duplicate world id {w.id!r}")
        p = 1.0 if w.probability is None else float(w.probability)
        if not math.isfinite(p) or p < 0.0:
            raise DecisionError(f"invalid probability for world {w.id!r}: {p!r}")
        raw[w.id] = p
    total = math.fsum(raw.values())
    if total <= 0.0:
        raise DecisionError("worlds must have positive total prior probability")
    prior = {wid: p / total for wid, p in raw.items()}
    if any(p > 0.0 and prior[wid] == 0.0 for wid, p in raw.items()):
        raise DecisionError("world probabilities underflow; supply representable prior weights")
    return prior


def option_block_reasons(
    opt: DecisionOption,
    support: Sequence[str],
    world_index: Mapping[str, WorldState],
    case_guardrails: Mapping[str, Optional[bool]],
) -> List[str]:
    reasons: List[str] = []
    # Only a no-change baseline may remain available under a failed intervention guardrail.
    safe_fallback = (
        opt.is_safe_fallback is True
        and opt.upfront_cost_currency == 0.0
        and not any(float(value) for value in opt.financial_payoff_by_world.values())
        and not any(float(value) for value in opt.exergy_avoided_by_world.values())
        and not opt.externalities_by_world
    )
    for name, val in sorted(case_guardrails.items()):
        if val is not True and not safe_fallback:
            state = "breached" if val is False else "unverified"
            reasons.append(f"case guardrail {state}: {name!r}")
    for name, val in sorted(opt.guardrails.items()):
        if val is not True:
            state = "breached" if val is False else "unverified"
            reasons.append(f"option guardrail {state}: {name!r}")
    for wid in support:
        protected = world_index[wid].protected_requirement_met
        if protected is not True and not safe_fallback:
            state = "violates" if protected is False else "has unverified"
            reasons.append(f"world {wid!r} {state} protected requirement")
        for name, val in sorted(opt.guardrails_by_world.get(wid, {}).items()):
            if val is not True:
                state = "breached" if val is False else "unverified"
                reasons.append(f"world {wid!r} guardrail {state}: {name!r}")
    return reasons


def expected_option_metrics(
    opt: DecisionOption,
    posterior: Mapping[str, float],
    sink_c: float,
) -> Dict[str, float]:
    gross = math.fsum(
        p * float(opt.financial_payoff_by_world.get(w, 0.0)) for w, p in posterior.items()
    )
    net = gross - opt.upfront_cost_currency
    mwh = math.fsum(
        p * float(opt.exergy_avoided_by_world.get(w, 0.0)) for w, p in posterior.items()
    )
    nets = [
        float(opt.financial_payoff_by_world.get(w, 0.0)) - opt.upfront_cost_currency
        for w, p in posterior.items()
        if p > _EPS
    ]
    return {
        "gross_currency": gross,
        "net_currency": net,
        "downside_net_currency": min(nets) if nets else 0.0,
        "upside_net_currency": max(nets) if nets else 0.0,
        "exergy_avoided_mwh_ex": mwh,
        "entropy_avoided_mj_per_k": entropy_from_exergy(mwh, sink_c),
    }


def best_admissible_on_posterior(
    options: Sequence[DecisionOption],
    posterior: Mapping[str, float],
    world_index: Mapping[str, WorldState],
    case_guardrails: Mapping[str, Optional[bool]],
    sink_c: float,
    *,
    possible_worlds: Optional[Sequence[str]] = None,
) -> Tuple[Optional[DecisionOption], Optional[Dict[str, float]], List[Dict[str, Any]]]:
    support = (
        sorted(w for w, p in posterior.items() if p > 0.0)
        if possible_worlds is None
        else possible_worlds
    )
    best_opt: Optional[DecisionOption] = None
    best_metrics: Optional[Dict[str, float]] = None
    best_key: Optional[Tuple[float, float, float, str]] = None
    blocked: List[Dict[str, Any]] = []
    for opt in options:
        reasons = option_block_reasons(opt, support, world_index, case_guardrails)
        if reasons:
            blocked.append({"option_id": opt.id, "label": opt.label, "reasons": reasons})
            continue
        metrics = expected_option_metrics(opt, posterior, sink_c)
        key = (
            metrics["net_currency"],
            metrics["exergy_avoided_mwh_ex"],
            -opt.upfront_cost_currency,
            opt.id,
        )
        if (
            best_key is None
            or key[:3] > best_key[:3]
            or (key[:3] == best_key[:3] and opt.id < best_key[3])
        ):
            best_opt, best_metrics, best_key = opt, metrics, key
    return best_opt, best_metrics, blocked


def evaluate_channel_policy(
    channel: ObservationChannel,
    options: Sequence[DecisionOption],
    prior: Mapping[str, float],
    world_index: Mapping[str, WorldState],
    case_guardrails: Mapping[str, Optional[bool]],
    sink_c: float,
) -> Dict[str, Any]:
    sig_law = channel.push_forward(prior)
    playbook: List[Dict[str, Any]] = []
    exp_net, exp_mwh, exp_cap, peak_act_cap = 0.0, 0.0, channel.cost, 0.0
    all_admissible = True

    for sig, sig_p in sorted(sig_law.items()):
        support = [w for w in channel.possible_worlds([sig]) if prior.get(w, 0.0) > 0.0]
        if not support:
            continue
        raw_post = {w: prior[w] * channel.matrix[w][sig] for w in support}
        mass = math.fsum(raw_post.values())
        if mass == 0.0:
            # Positive factors can underflow as a product; safety support still survives.
            log_mass = {w: math.log(prior[w]) + math.log(channel.matrix[w][sig]) for w in support}
            largest = max(log_mass.values())
            raw_post = {w: math.exp(value - largest) for w, value in log_mass.items()}
            mass = math.fsum(raw_post.values())
        post = {w: v / mass for w, v in raw_post.items()}
        opt, metrics, blocked = best_admissible_on_posterior(
            options, post, world_index, case_guardrails, sink_c, possible_worlds=support
        )
        if opt is None or metrics is None:
            all_admissible = False
            playbook.append(
                {
                    "signal": sig,
                    "signal_probability": sig_p,
                    "possible_worlds": list(support),
                    "recommended_option_id": None,
                    "recommended_option_label": None,
                    "admissible": False,
                    "expected_net_currency": 0.0,
                    "expected_exergy_avoided_mwh_ex": 0.0,
                    "expected_entropy_avoided_mj_per_k": 0.0,
                    "upfront_cost_currency": 0.0,
                    "blocked_reasons": [b["reasons"] for b in blocked],
                }
            )
            continue
        exp_net += sig_p * metrics["net_currency"]
        exp_mwh += sig_p * metrics["exergy_avoided_mwh_ex"]
        exp_cap += sig_p * opt.upfront_cost_currency
        peak_act_cap = max(peak_act_cap, opt.upfront_cost_currency)
        playbook.append(
            {
                "signal": sig,
                "signal_probability": sig_p,
                "possible_worlds": list(support),
                "recommended_option_id": opt.id,
                "recommended_option_label": opt.label,
                "admissible": True,
                "expected_net_currency": metrics["net_currency"],
                "expected_exergy_avoided_mwh_ex": metrics["exergy_avoided_mwh_ex"],
                "expected_entropy_avoided_mj_per_k": metrics["entropy_avoided_mj_per_k"],
                "upfront_cost_currency": opt.upfront_cost_currency,
            }
        )
    return {
        "channel_id": channel.id,
        "description": channel.description,
        "check_cost_currency": channel.cost,
        "all_signals_admissible": all_admissible,
        "expected_net_before_check_cost_currency": exp_net,
        "expected_net_after_check_cost_currency": exp_net - channel.cost,
        "expected_capital_currency": exp_cap,
        "peak_capital_currency": channel.cost + peak_act_cap,
        "expected_exergy_avoided_mwh_ex": exp_mwh,
        "expected_entropy_avoided_mj_per_k": entropy_from_exergy(exp_mwh, sink_c),
        "playbook": playbook,
    }


def perfect_information_benchmark(
    options: Sequence[DecisionOption],
    prior: Mapping[str, float],
    world_index: Mapping[str, WorldState],
    case_guardrails: Mapping[str, Optional[bool]],
    sink_c: float,
    blind_opt: Optional[DecisionOption],
    blind_net: float,
    blind_mwh: float,
) -> Dict[str, Any]:
    """Compute perfect-foresight benchmark (upper bound on any check or simulator)."""
    pi_net, pi_mwh = 0.0, 0.0
    pi_actions: Dict[str, Optional[str]] = {}
    for wid, p in sorted(prior.items()):
        w_opt, w_m, _ = best_admissible_on_posterior(
            options, {wid: 1.0}, world_index, case_guardrails, sink_c
        )
        pi_actions[wid] = w_opt.id if w_opt is not None else None
        if w_m is not None:
            pi_net += p * w_m["net_currency"]
            pi_mwh += p * w_m["exergy_avoided_mwh_ex"]
    evpi_cur = max(0.0, pi_net - blind_net) if blind_opt is not None else max(0.0, pi_net)
    return {
        "expected_net_currency": pi_net,
        "expected_exergy_avoided_mwh_ex": pi_mwh,
        "evpi_currency": evpi_cur,
        "evpi_exergy_avoided_mwh_ex": pi_mwh - blind_mwh,
        "optimal_option_by_world": pi_actions,
    }
