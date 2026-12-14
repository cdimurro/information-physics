"""Account construction, JSON parsing, and CLI formatting for RBI."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from .accounts import RealValueAccount, build_real_value_account
from .channels import ObservationChannel, blind_channel
from .complexity import (
    ComputeBudgetStep,
    ResourceBoundedIdentifiability,
    evaluate_resource_bounded_identifiability,
)
from .identification import WorldState
from .measurement import sensor_channel


def protected_worlds_separated(worlds: Sequence[WorldState], channel: ObservationChannel) -> bool:
    """True when at least one safe world exists and signals separate unsafe worlds."""
    safe_map = {w.id: w.protected_requirement_met for w in worlds}
    if all(safe_map.values()):
        return True
    if not any(safe_map.values()):
        return False
    for sig in channel.signal_support(safe_map.keys()):
        support = channel.possible_worlds([sig])
        if len({safe_map[wid] for wid in support if wid in safe_map}) > 1:
            return False
    return True


def build_rbi_account(
    *,
    case_id: str,
    claim: str,
    affected_party: str,
    currency: str,
    fidelity_tier: str,
    sink_c: float,
    authorized_budget_units: int,
    min_id_b: Optional[int],
    separated_now: bool,
    prot_now: bool,
    act_voc: float,
    act_mwh: float,
    act_ent: float,
    act_gap: float,
    guardrails: Optional[Mapping[str, Optional[bool]]],
) -> RealValueAccount:
    """Build the non-compensatory Real-Value Account gating compute-bounded claims."""
    eff_guardrails: Dict[str, Optional[bool]] = dict(guardrails or {})
    eff_guardrails["claim_identified_within_compute_budget"] = separated_now
    eff_guardrails["protected_worlds_separated"] = prot_now
    return build_real_value_account(
        id=f"{case_id}:rbi_B{authorized_budget_units}",
        label=f"{claim} (authorized compute B={authorized_budget_units})",
        account_type="intervention_change",
        affected_party=affected_party,
        unit="MWh_ex",
        currency=currency,
        fidelity_tier=fidelity_tier if separated_now else "F0",
        dimensions={
            "financial_cash_flow": act_voc,
            "exergy_destruction_avoided_mwh_ex": -act_mwh if act_mwh > 0.0 else 0.0,
            "entropy_avoided_mj_per_k": -act_ent if act_ent > 0.0 else 0.0,
        },
        guardrails=eff_guardrails,
        notes=(
            f"authorized_budget_units={authorized_budget_units}; "
            f"B*={min_id_b}; computational_gap={act_gap:.6g}",
            f"measured compute energy={act_mwh:.6g} MWh_ex ({act_ent:.6g} MJ/K at T0={sink_c} C)",
        ),
    )


def _parse_step_channel(
    raw: Mapping[str, Any], worlds: Sequence[WorldState], budget_units: int
) -> ObservationChannel:
    cid = str(raw.get("id", f"verifier_B{budget_units}"))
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
        description=str(raw.get("description", f"blind verifier at B={budget_units}")),
        cost=float(raw.get("cost", 0.0)),
    )


def evaluate_resource_bounded_identifiability_from_dict(
    payload: Mapping[str, Any],
) -> ResourceBoundedIdentifiability:
    """Parse a JSON payload and evaluate Resource-Bounded Identifiability."""
    worlds = [
        WorldState(
            id=str(w["id"]),
            description=str(w.get("description", "")),
            value=float(w["value"]),
            probability=w.get("probability"),
            protected_requirement_met=bool(w.get("protected_requirement_met", True)),
            exergy_destroyed_mwh=w.get("exergy_destroyed_mwh"),
        )
        for w in payload["worlds"]
    ]
    steps = [
        ComputeBudgetStep(
            budget_units=int(item["budget_units"]),
            channel=_parse_step_channel(item["channel"], worlds, int(item["budget_units"])),
            compute_cost_currency=float(item.get("compute_cost_currency", 0.0)),
            compute_energy_mwh_ex=float(item.get("compute_energy_mwh_ex", 0.0)),
            description=str(item.get("description", "")),
        )
        for item in payload["budget_steps"]
    ]
    return evaluate_resource_bounded_identifiability(
        claim=str(payload["claim"]),
        threshold=float(payload["threshold"]),
        worlds=worlds,
        budget_steps=steps,
        authorized_budget_units=int(payload["authorized_budget_units"]),
        relation=str(payload.get("relation", "at_least")),
        currency=str(payload.get("currency", "USD")),
        sink_c=float(payload.get("sink_c", 20.0)),
        case_id=str(payload.get("case_id", "rbi-case")),
        affected_party=str(payload.get("affected_party", "decision_maker")),
        fidelity_tier=str(payload.get("fidelity_tier", "F2")),
        guardrails=payload.get("guardrails"),
    )


def format_resource_bounded_identifiability(res: Mapping[str, Any]) -> List[str]:
    """Render an RBI evaluation as concise human-readable terminal lines."""
    cur = str(res["currency"])
    acc = res["account"]
    tag = "ADMISSIBLE" if acc["admissible"] else "INADMISSIBLE"
    lines = [
        f"Resource-Bounded Identifiability: {res['claim']} ({res['case_id']})",
        f"Authorized compute B = {res['authorized_budget_units']} "
        f"(active B = {res['active_budget_units']}, "
        f"B* = {res['minimum_identifying_budget_units']}, "
        f"decision_ready = {res['decision_ready']})",
        f"EVPI = {float(res['evpi']):,.2f} {cur} | "
        f"active EVSI = {float(res['active_evsi']):,.2f} {cur} | "
        f"computational gap = {float(res['computational_gap']):,.2f} {cur}",
        f"Compute cost = {float(res['active_compute_cost_currency']):,.2f} {cur} | "
        f"measured energy = {float(res['active_compute_energy_mwh_ex']):.4g} MWh_ex "
        f"({float(res['active_compute_entropy_mj_per_k']):.4g} MJ/K) | "
        f"net VoC = {float(res['active_net_voc_currency']):+,.2f} {cur}",
        "Budget ladder:",
    ]
    for row in res.get("budget_ladder") or ():
        mark = "*" if row["within_authorized_budget"] else " "
        lines.append(
            f"  {mark} B={row['budget_units']} ({row['channel_id']}): "
            f"separated={row['claim_separated_by_signals']}, "
            f"ready={row['decision_ready']}, "
            f"EVSI={float(row['evsi']):,.2f}, "
            f"cost={float(row['compute_cost_currency']):,.2f}, "
            f"net_VoC={float(row['net_voc_currency']):+,.2f} {cur}"
        )
    reasons = "; ".join(acc.get("inadmissibility_reasons") or ())
    suffix = f" ({reasons})" if reasons else ""
    lines.append(f"Account [{tag}] {acc['label']}{suffix}")
    return lines
