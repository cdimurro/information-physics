"""The Physics of Measurement Economics & Non-Compensatory Measurement Accounting.

Answers the practical energy and industrial instrumentation question in one call:
  1. What is data blindness (F0 / coarse telemetry) costing right now in wasted
     exergy (MWh_ex), generated entropy (MJ/K), hidden information (nats/bits),
     and real money ($)?
  2. Which sensor, meter, assay, or audit pays for itself first (real dollar
     net VoI, ROI multiple, payback period, and break-even $/MWh_ex)?
  3. How do physical savings, real cash flow, and hard non-compensatory
     guardrails look side-by-side without blending units into one distorted score?
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .accounts import RealValueAccount
from .channels import ChannelProjection, ObservationChannel, channel_projection
from .exergy_voi import (
    ExergyVoIError,
    entropy_from_exergy,
    exergy_cost_from_currency,
    value_of_exergy_information,
)
from .identification import WorldState


class MeasurementError(ValueError):
    """Raised when measurement-economics inputs are physically or economically invalid."""


def sensor_channel(
    id: str,
    worlds: Sequence[WorldState],
    *,
    accuracy: float = 0.95,
    cost: float = 0.0,
    description: str = "",
) -> ObservationChannel:
    """Build a validated sensor channel from a plain accuracy in ``[0, 1]``.

    With probability ``accuracy`` the sensor emits the true world state; with
    probability ``1 - accuracy`` it emits ``"unresolved"`` (leaving the prior
    unchanged). ``cost`` is carried directly in the caller's unit (currency or
    ``MWh_ex``).
    """
    if not worlds:
        raise MeasurementError("at least one world is required")
    if not math.isfinite(accuracy) or not (0.0 <= accuracy <= 1.0):
        raise MeasurementError(f"accuracy must be in [0, 1], got {accuracy!r}")
    if not math.isfinite(cost) or cost < 0.0:
        raise MeasurementError(f"cost must be finite and non-negative, got {cost!r}")
    matrix: Dict[str, Dict[str, float]] = {}
    for w in worlds:
        if accuracy == 1.0:
            matrix[w.id] = {w.id: 1.0}
        elif accuracy == 0.0:
            matrix[w.id] = {"unresolved": 1.0}
        else:
            matrix[w.id] = {w.id: accuracy, "unresolved": 1.0 - accuracy}
    return ObservationChannel(
        id=id,
        matrix=matrix,
        description=description or f"{accuracy * 100:.0f}%-accurate physical measurement",
        cost=float(cost),
    )


def _guardrail_cleared_by_channel(
    worlds: Sequence[WorldState], channel: ObservationChannel
) -> bool:
    """True when at least one safe world exists and signals separate unsafe worlds."""
    safe_map = {w.id: w.protected_requirement_met for w in worlds}
    if all(safe_map.values()):
        return True
    if not any(safe_map.values()):
        return False
    for sig in channel.signal_support(safe_map.keys()):
        support = channel.possible_worlds([sig])
        flags = {safe_map[wid] for wid in support if wid in safe_map}
        if len(flags) > 1:
            return False
    return True


def _rescale_cost(channel: ObservationChannel, price_per_mwh_ex: float) -> ObservationChannel:
    return ObservationChannel(
        id=channel.id,
        matrix=channel.matrix,
        description=channel.description,
        cost=exergy_cost_from_currency(channel.cost, price_per_mwh_ex),
    )


@dataclass(frozen=True)
class MeasurementEconomics:
    """Complete physical, informational, monetary, and non-compensatory evaluation."""

    case_id: str
    title: str
    currency: str
    horizon_label: str
    sink_c: float
    exergy_price_per_mwh_ex: float
    current_channel_id: str
    current_fidelity: str
    expected_exergy_destruction_mwh_ex: float
    blindness_cost_mwh_ex: float
    blindness_cost_mj_per_k: float
    blindness_cost_currency: float
    projection: ChannelProjection
    ranked_measurements: Tuple[Dict[str, Any], ...]
    recommended_measurement: Optional[Dict[str, Any]]
    status_quo_account: RealValueAccount
    recommended_account: Optional[RealValueAccount]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "title": self.title,
            "currency": self.currency,
            "horizon_label": self.horizon_label,
            "sink_c": self.sink_c,
            "exergy_price_per_mwh_ex": self.exergy_price_per_mwh_ex,
            "current_channel_id": self.current_channel_id,
            "current_fidelity": self.current_fidelity,
            "expected_exergy_destruction_mwh_ex": self.expected_exergy_destruction_mwh_ex,
            "blindness_cost": {
                "mwh_ex": self.blindness_cost_mwh_ex,
                "mj_per_k": self.blindness_cost_mj_per_k,
                "currency": self.currency,
                "amount": self.blindness_cost_currency,
                "hidden_information_nats": self.projection.hidden_residual_nats,
                "hidden_information_bits": self.projection.hidden_residual_nats / math.log(2.0),
                "information_retention_ratio": self.projection.information_retention_ratio,
            },
            "ranked_measurements": [dict(item) for item in self.ranked_measurements],
            "recommended_measurement": (
                dict(self.recommended_measurement)
                if self.recommended_measurement is not None
                else None
            ),
            "accounts": [
                self.status_quo_account.to_dict(),
                *(
                    [self.recommended_account.to_dict()]
                    if self.recommended_account is not None
                    else []
                ),
            ],
        }


def price_measurement(
    *,
    case_id: str,
    title: str,
    worlds: Sequence[WorldState],
    current_channel: ObservationChannel,
    candidate_measurements: Sequence[ObservationChannel],
    exergy_price_per_mwh_ex: float,
    currency: str = "USD",
    sink_c: float = 20.0,
    affected_party: str = "facility_operator",
    current_fidelity: str = "F0",
    measured_fidelity: str = "F2",
    guardrails: Optional[Mapping[str, Optional[bool]]] = None,
    horizon_label: str = "annual",
) -> MeasurementEconomics:
    """Price measurement blindness and candidate sensors in MWh_ex, MJ/K, and real money.

    ``cost`` on ``current_channel`` and ``candidate_measurements`` is denominated
    directly in ``currency`` (e.g. USD). Financial capture, physical exergy/entropy
    gains, and non-compensatory guardrails are emitted in separate vector accounts.
    """
    from ._portfolio import build_measurement_accounts

    if not worlds:
        raise MeasurementError("at least one world is required")
    if not math.isfinite(exergy_price_per_mwh_ex) or exergy_price_per_mwh_ex <= 0.0:
        raise MeasurementError(
            f"exergy_price_per_mwh_ex must be finite and positive, got {exergy_price_per_mwh_ex!r}"
        )
    try:
        voi = value_of_exergy_information(
            worlds,
            _rescale_cost(current_channel, exergy_price_per_mwh_ex),
            [_rescale_cost(ch, exergy_price_per_mwh_ex) for ch in candidate_measurements],
            sink_c=sink_c,
            exergy_price_per_mwh_ex=exergy_price_per_mwh_ex,
        )
    except ExergyVoIError as exc:
        raise MeasurementError(str(exc)) from exc

    raw_prior = {w.id: (1.0 if w.probability is None else float(w.probability)) for w in worlds}
    mass = math.fsum(raw_prior.values())
    prior = {wid: val / mass for wid, val in raw_prior.items()}
    worst = max(worlds, key=lambda w: float(w.exergy_destroyed_mwh or 0.0)).id
    # D(delta_worst || prior) = -ln(prior[worst]) is finite and measures the
    # information needed to distinguish the worst destruction state from the prior.
    projection = channel_projection({worst: 1.0}, prior, current_channel)

    blind_mwh = max(0.0, voi.evpi_mwh_ex - voi.evsi_mwh_ex)
    blind_ent = entropy_from_exergy(blind_mwh, sink_c)
    blind_money = blind_mwh * exergy_price_per_mwh_ex

    ch_by_id = {current_channel.id: current_channel, **{c.id: c for c in candidate_measurements}}
    named_ok = all(v is True for v in (guardrails or {}).values())
    ranked: List[Dict[str, Any]] = []
    for item in voi.ranked_channels:
        cid = str(item["channel_id"])
        ch = ch_by_id[cid]
        inc_mwh = max(0.0, float(item["evsi_mwh_ex"]) - voi.evsi_mwh_ex)
        inc_ent = entropy_from_exergy(inc_mwh, sink_c)
        gross = inc_mwh * exergy_price_per_mwh_ex
        cost_cur = ch.cost
        net_cur = gross - cost_cur
        cleared = _guardrail_cleared_by_channel(worlds, ch)
        admissible = (
            cleared and named_ok and (cid != current_channel.id or current_fidelity != "F0")
        )
        if cid == current_channel.id:
            action = "baseline_current_channel"
        elif not (cleared and named_ok):
            action = "blocked_by_guardrail"
        elif net_cur > 0.0:
            action = "deploy"
        else:
            action = "skip_negative_net_voi"
        ranked.append(
            {
                "channel_id": cid,
                "description": ch.description,
                "evsi_mwh_ex": float(item["evsi_mwh_ex"]),
                "incremental_evsi_mwh_ex": inc_mwh,
                "incremental_entropy_avoided_mj_per_k": inc_ent,
                "gross_savings_currency": gross,
                "measurement_cost_currency": cost_cur,
                "net_voi_currency": net_cur,
                "net_voi_mwh_ex": (
                    inc_mwh - exergy_cost_from_currency(cost_cur, exergy_price_per_mwh_ex)
                ),
                "roi_multiple": (gross / cost_cur) if cost_cur > 0.0 else None,
                "payback_periods": (cost_cur / gross) if gross > 0.0 else None,
                "breakeven_exergy_price": (cost_cur / inc_mwh) if inc_mwh > 0.0 else None,
                "guardrail_cleared": cleared,
                "admissible": admissible,
                "recommended_action": action,
            }
        )

    ranked.sort(
        key=lambda r: (
            0 if r["recommended_action"] == "deploy" else (1 if r["admissible"] else 2),
            -float(r["net_voi_currency"]),
            str(r["channel_id"]),
        )
    )
    candidates_only = [r for r in ranked if r["channel_id"] != current_channel.id]
    top = candidates_only[0] if candidates_only else None
    sq_acc, rec_acc = build_measurement_accounts(
        case_id=case_id,
        title=title,
        currency=currency,
        horizon_label=horizon_label,
        affected_party=affected_party,
        current_channel=current_channel,
        current_fidelity=current_fidelity,
        measured_fidelity=measured_fidelity,
        current_cleared=_guardrail_cleared_by_channel(worlds, current_channel),
        blind_mwh=blind_mwh,
        blind_ent=blind_ent,
        blind_money=blind_money,
        exergy_price_per_mwh_ex=exergy_price_per_mwh_ex,
        guardrails=guardrails,
        top=top,
    )
    return MeasurementEconomics(
        case_id=case_id,
        title=title,
        currency=currency,
        horizon_label=horizon_label,
        sink_c=sink_c,
        exergy_price_per_mwh_ex=exergy_price_per_mwh_ex,
        current_channel_id=current_channel.id,
        current_fidelity=current_fidelity,
        expected_exergy_destruction_mwh_ex=voi.expected_exergy_destruction_mwh_ex,
        blindness_cost_mwh_ex=blind_mwh,
        blindness_cost_mj_per_k=blind_ent,
        blindness_cost_currency=blind_money,
        projection=projection,
        ranked_measurements=tuple(ranked),
        recommended_measurement=top,
        status_quo_account=sq_acc,
        recommended_account=rec_acc,
    )
