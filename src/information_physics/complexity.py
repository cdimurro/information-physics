"""Resource-Bounded Identifiability (RBI) under deterministic anytime compute budgets.

Models a deterministic anytime verifier, simulator, or audit procedure at integer
compute budget ``B`` (solver nodes, scenarios, or verification steps, never wall-
clock seconds) as a genuine observation channel ``C0(B)``.

Non-compensatory rule: if a claim remains unidentified within the caller's
``authorized_budget_units``, the emitted Real-Value Account is strictly
inadmissible (``admissible = False``) regardless of positive expected payoff.
Compute energy is accounted in real measured ``MWh_ex`` and ``MJ/K`` (never
Landauer pseudo-savings).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .accounts import RealValueAccount
from .channels import ObservationChannel
from .exergy_voi import entropy_from_exergy
from .identification import CLAIM_RELATIONS, WorldState, evaluate_channel_identification

_EPS = 1e-12


class ComplexityError(ValueError):
    """Raised when resource-bounded identifiability inputs are invalid."""


@dataclass(frozen=True)
class ComputeBudgetStep:
    """One deterministic anytime verification channel at integer budget ``budget_units``."""

    budget_units: int
    channel: ObservationChannel
    compute_cost_currency: float = 0.0
    compute_energy_mwh_ex: float = 0.0
    description: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.budget_units, bool) or not isinstance(self.budget_units, int):
            raise ComplexityError(f"budget_units must be an int, got {self.budget_units!r}")
        if self.budget_units < 0:
            raise ComplexityError(f"budget_units must be >= 0, got {self.budget_units!r}")
        if not math.isfinite(self.compute_cost_currency) or self.compute_cost_currency < 0.0:
            raise ComplexityError(
                f"compute_cost_currency must be finite and >= 0, got {self.compute_cost_currency!r}"
            )
        if not math.isfinite(self.compute_energy_mwh_ex) or self.compute_energy_mwh_ex < 0.0:
            raise ComplexityError(
                f"compute_energy_mwh_ex must be finite and >= 0, got {self.compute_energy_mwh_ex!r}"
            )


@dataclass(frozen=True)
class ResourceBoundedIdentifiability:
    """Audit of claim identifiability and Value of Computation across compute budgets."""

    case_id: str
    claim: str
    threshold: float
    relation: str
    currency: str
    sink_c: float
    authorized_budget_units: int
    active_budget_units: Optional[int]
    active_channel_id: Optional[str]
    claim_status: str
    identified_value_interval: Tuple[float, float]
    identifiable_within_authorized_budget: bool
    protected_worlds_separated: bool
    decision_ready: bool
    unconditional_go_permitted: bool
    minimum_identifying_budget_units: Optional[int]
    minimum_decision_ready_budget_units: Optional[int]
    evpi: float
    active_evsi: float
    computational_gap: float
    active_compute_cost_currency: float
    active_compute_energy_mwh_ex: float
    active_compute_entropy_mj_per_k: float
    active_net_voc_currency: float
    monotone_evsi_verified: bool
    recommended_budget_units: Optional[int]
    budget_ladder: Tuple[Dict[str, Any], ...]
    account: RealValueAccount

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "claim": self.claim,
            "threshold": self.threshold,
            "relation": self.relation,
            "currency": self.currency,
            "sink_c": self.sink_c,
            "authorized_budget_units": self.authorized_budget_units,
            "active_budget_units": self.active_budget_units,
            "active_channel_id": self.active_channel_id,
            "claim_status": self.claim_status,
            "identified_value_interval": list(self.identified_value_interval),
            "identifiable_within_authorized_budget": self.identifiable_within_authorized_budget,
            "protected_worlds_separated": self.protected_worlds_separated,
            "decision_ready": self.decision_ready,
            "unconditional_go_permitted": self.unconditional_go_permitted,
            "minimum_identifying_budget_units": self.minimum_identifying_budget_units,
            "minimum_decision_ready_budget_units": self.minimum_decision_ready_budget_units,
            "evpi": self.evpi,
            "active_evsi": self.active_evsi,
            "computational_gap": self.computational_gap,
            "active_compute_cost_currency": self.active_compute_cost_currency,
            "active_compute_energy_mwh_ex": self.active_compute_energy_mwh_ex,
            "active_compute_entropy_mj_per_k": self.active_compute_entropy_mj_per_k,
            "active_net_voc_currency": self.active_net_voc_currency,
            "monotone_evsi_verified": self.monotone_evsi_verified,
            "recommended_budget_units": self.recommended_budget_units,
            "budget_ladder": [dict(row) for row in self.budget_ladder],
            "account": self.account.to_dict(),
        }


def evaluate_resource_bounded_identifiability(
    *,
    claim: str,
    threshold: float,
    worlds: Sequence[WorldState],
    budget_steps: Sequence[ComputeBudgetStep],
    authorized_budget_units: int,
    relation: str = "at_least",
    currency: str = "USD",
    sink_c: float = 20.0,
    case_id: str = "rbi-case",
    affected_party: str = "decision_maker",
    fidelity_tier: str = "F2",
    guardrails: Optional[Mapping[str, Optional[bool]]] = None,
) -> ResourceBoundedIdentifiability:
    """Evaluate claim identifiability along a deterministic compute-budget ladder."""
    from ._complexity_io import build_rbi_account, protected_worlds_separated

    if not worlds:
        raise ComplexityError("at least one world is required")
    if not budget_steps:
        raise ComplexityError("at least one compute budget step is required")
    if relation not in CLAIM_RELATIONS:
        raise ComplexityError(f"relation must be one of {CLAIM_RELATIONS}, got {relation!r}")
    if isinstance(authorized_budget_units, bool) or not isinstance(authorized_budget_units, int):
        raise ComplexityError("authorized_budget_units must be an int")
    if authorized_budget_units < 0:
        raise ComplexityError(
            f"authorized_budget_units must be >= 0, got {authorized_budget_units!r}"
        )

    ordered = sorted(budget_steps, key=lambda s: s.budget_units)
    if len({s.budget_units for s in ordered}) != len(ordered):
        raise ComplexityError("budget_steps must have unique budget_units values")

    ladder: List[Dict[str, Any]] = []
    baseline_evsi: Optional[float] = None
    prev_evsi: Optional[float] = None
    evpi, monotone_ok = 0.0, True
    min_id_b: Optional[int] = None
    min_ready_b: Optional[int] = None

    for step in ordered:
        ident = evaluate_channel_identification(
            claim=claim,
            threshold=threshold,
            worlds=worlds,
            channels=[step.channel],
            current_channel_id=step.channel.id,
            relation=relation,
        )
        evpi = ident.evpi
        baseline_evsi = ident.evsi if baseline_evsi is None else baseline_evsi
        if prev_evsi is not None and ident.evsi + _EPS < prev_evsi:
            monotone_ok = False
        prev_evsi = ident.evsi

        sigs = ident.signal_identifications
        separated = bool(sigs) and all(
            s.claim_status in ("supported", "not_supported") for s in sigs
        )
        prot_sep = protected_worlds_separated(worlds, step.channel)
        if separated and min_id_b is None:
            min_id_b = step.budget_units
        if separated and prot_sep and min_ready_b is None:
            min_ready_b = step.budget_units

        gain = max(0.0, ident.evsi - baseline_evsi)
        ladder.append(
            {
                "budget_units": step.budget_units,
                "channel_id": step.channel.id,
                "description": step.description or step.channel.description,
                "within_authorized_budget": step.budget_units <= authorized_budget_units,
                "claim_status": ident.claim_status,
                "claim_separated_by_signals": separated,
                "protected_worlds_separated": prot_sep,
                "decision_ready": separated and prot_sep,
                "unconditional_go_permitted": ident.go_permitted,
                "identified_value_interval": list(ident.identified_value_interval),
                "max_signal_interval_width": max(
                    (s.identified_interval[1] - s.identified_interval[0] for s in sigs), default=0.0
                ),
                "evsi": ident.evsi,
                "computational_gap": max(0.0, ident.evpi - ident.evsi),
                "compute_cost_currency": step.compute_cost_currency,
                "compute_energy_mwh_ex": step.compute_energy_mwh_ex,
                "compute_entropy_mj_per_k": entropy_from_exergy(step.compute_energy_mwh_ex, sink_c),
                "gross_voc_currency": gain,
                "net_voc_currency": gain - step.compute_cost_currency,
            }
        )

    feasible = [row for row in ladder if row["within_authorized_budget"]]
    active = feasible[-1] if feasible else None
    vals = [w.value for w in worlds]
    interval = (
        (min(vals), max(vals))
        if active is None
        else (
            float(active["identified_value_interval"][0]),
            float(active["identified_value_interval"][1]),
        )
    )
    separated_now = bool(active and active["claim_separated_by_signals"])
    prot_now = bool(active and active["protected_worlds_separated"])
    act_voc = float(active["net_voc_currency"]) if active else 0.0
    act_mwh = float(active["compute_energy_mwh_ex"]) if active else 0.0
    act_ent = float(active["compute_entropy_mj_per_k"]) if active else 0.0
    act_gap = float(active["computational_gap"]) if active else evpi

    best_step = max(
        ladder,
        key=lambda r: (
            1 if r["decision_ready"] else 0,
            float(r["net_voc_currency"]),
            -int(r["budget_units"]),
        ),
    )
    account = build_rbi_account(
        case_id=case_id,
        claim=claim,
        affected_party=affected_party,
        currency=currency,
        fidelity_tier=fidelity_tier,
        sink_c=sink_c,
        authorized_budget_units=authorized_budget_units,
        min_id_b=min_id_b,
        separated_now=separated_now,
        prot_now=prot_now,
        act_voc=act_voc,
        act_mwh=act_mwh,
        act_ent=act_ent,
        act_gap=act_gap,
        guardrails=guardrails,
    )
    return ResourceBoundedIdentifiability(
        case_id=case_id,
        claim=claim,
        threshold=float(threshold),
        relation=relation,
        currency=currency,
        sink_c=float(sink_c),
        authorized_budget_units=authorized_budget_units,
        active_budget_units=int(active["budget_units"]) if active else None,
        active_channel_id=str(active["channel_id"]) if active else None,
        claim_status=str(active["claim_status"]) if active else "unidentified",
        identified_value_interval=interval,
        identifiable_within_authorized_budget=separated_now,
        protected_worlds_separated=prot_now,
        decision_ready=separated_now and prot_now and account.admissible,
        unconditional_go_permitted=bool(active and active["unconditional_go_permitted"])
        and account.admissible,
        minimum_identifying_budget_units=min_id_b,
        minimum_decision_ready_budget_units=min_ready_b,
        evpi=evpi,
        active_evsi=float(active["evsi"]) if active else 0.0,
        computational_gap=act_gap,
        active_compute_cost_currency=float(active["compute_cost_currency"]) if active else 0.0,
        active_compute_energy_mwh_ex=act_mwh,
        active_compute_entropy_mj_per_k=act_ent,
        active_net_voc_currency=act_voc,
        monotone_evsi_verified=monotone_ok,
        recommended_budget_units=int(best_step["budget_units"]),
        budget_ladder=tuple(ladder),
        account=account,
    )
