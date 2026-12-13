"""Interop bridge to the Exergy Lab stack.

Exergy is the physical currency of the wider stack; this module converts an
Exergy Match or a ledger record into Information-Capital objects, and prices
what a better sensor would be worth in avoided exergy destruction.

``F0`` is treated as an *unidentified* channel, never as a zero: a source that
does not state a temperature has not told us the temperature is cold.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple

from .accounts import RealValueAccount, build_real_value_account
from .channels import ChannelProjection, ObservationChannel, channel_projection
from .exergy_voi import SINK_K_OFFSET, entropy_from_exergy
from .identification import IdentificationResult, WorldState, evaluate_channel_identification


class BridgeError(ValueError):
    """Raised when an upstream Exergy Lab payload lacks required structure."""


def _number(payload: Mapping[str, object], key: str, default: Optional[float] = None) -> float:
    value = payload.get(key, default)
    if value is None:
        raise BridgeError(f"missing numeric field {key!r}")
    number = float(value)  # type: ignore[arg-type]
    if not math.isfinite(number):
        raise BridgeError(f"field {key!r} must be finite, got {value!r}")
    return number


def from_exergy_match(match: Mapping[str, object]) -> RealValueAccount:
    """Convert an Exergy Match result into an ``intervention_change`` account."""
    sink_c = _number(match, "sink_c", 20.0)
    avoided = match.get("exergy_destruction_avoided_mwh")
    if avoided is None and "exergy_destroyed_before_mwh" in match:
        avoided = _number(match, "exergy_destroyed_before_mwh") - _number(
            match, "exergy_destroyed_after_mwh"
        )
    if avoided is None:
        raise BridgeError(
            "match must provide exergy_destruction_avoided_mwh or before/after destruction"
        )
    avoided_mwh = max(0.0, float(avoided))
    entropy = entropy_from_exergy(avoided_mwh, sink_c)
    source_fx = match.get("source_fx")
    demand_fx = match.get("demand_fx")
    notes = [f"canonical sink T0 = {sink_c} C"]
    if source_fx is not None and demand_fx is not None:
        notes.append(f"exergy matching source fx={source_fx} to demand fx={demand_fx}")
    return build_real_value_account(
        id=str(match.get("id", "exergy-match")),
        label=str(match.get("label", "Exergy-matched intervention")),
        account_type="intervention_change",
        affected_party=str(match.get("affected_party", "biosphere_and_society")),
        unit="MWh_ex",
        fidelity_tier=str(match.get("fidelity_tier", "F2")),
        dimensions={
            "exergy_destruction_avoided_mwh_ex": avoided_mwh,
            "entropy_avoided_mj_per_k": entropy,
        },
        protected_threshold_met=match.get("protected_threshold_met"),  # type: ignore[arg-type]
        notes=notes,
    )


def _bands(record: Mapping[str, object]) -> List[Tuple[str, float, float]]:
    """Deterministic temperature bands, narrowed when the record states a range."""
    low = record.get("source_c_min")
    high = record.get("source_c_max")
    if low is not None and high is not None and float(low) < float(high):
        a, b = float(low), float(high)
        mid = 0.5 * (a + b)
        return [
            (f"band_low_{a:g}C", a, mid),
            (f"band_mid_{mid:g}C", mid, mid),
            (f"band_high_{b:g}C", mid, b),
        ]
    source = record.get("source_c")
    if source is not None:
        value = float(source)
        return [
            (f"source_below_{value:g}C", value - 100.0, value - 50.0),
            (f"source_at_{value:g}C", value, value),
            (f"source_above_{value:g}C", value + 50.0, value + 100.0),
        ]
    return [("cold_150C", 150.0, 150.0), ("warm_300C", 300.0, 300.0), ("hot_600C", 600.0, 600.0)]


def _fx(temperature_c: float, sink_c: float) -> float:
    """Carnot-limited heat exergy factor, clamped to the physical unit interval."""
    t_k = temperature_c + SINK_K_OFFSET
    sink_k = sink_c + SINK_K_OFFSET
    if t_k <= 0.0:
        return 0.0
    return max(0.0, min(1.0, 1.0 - sink_k / t_k))


@dataclass(frozen=True)
class LedgerInterop:
    """Ledger record mapped into an account, a channel and an identification."""

    record_id: str
    fidelity_tier: str
    unidentified: bool
    account: RealValueAccount
    channel: ObservationChannel
    projection: ChannelProjection
    identification: IdentificationResult
    measurement_recommendation: Dict[str, object]

    def to_dict(self) -> Dict[str, object]:
        return {
            "record_id": self.record_id,
            "fidelity_tier": self.fidelity_tier,
            "unidentified": self.unidentified,
            "account": self.account.to_dict(),
            "channel": self.channel.to_dict(),
            "projection": self.projection.to_dict(),
            "identification": self.identification.to_dict(),
            "measurement_recommendation": dict(self.measurement_recommendation),
        }


def from_exergy_ledger_record(
    record: Mapping[str, object], *, sink_c: float = 20.0, demand_fx: float = 0.5
) -> LedgerInterop:
    """Ingest an energy, material or biosphere row, keeping ``F0`` unidentified."""
    record_id = str(record.get("record_id") or record.get("source_id") or "ledger-record")
    temperature_basis = str(record.get("temperature_basis", "stated"))
    declared_tier = record.get("fidelity_tier")
    fidelity = (
        str(declared_tier)
        if declared_tier
        else ("F0" if temperature_basis == "not_stated" else "F2")
    )
    unidentified = fidelity == "F0" or temperature_basis == "not_stated"
    bands = _bands(record)
    worlds = [
        WorldState(
            id=name,
            description=f"source temperature band around {temp:g} C",
            value=_fx(temp, sink_c),
            exergy_destroyed_mwh=float(record.get("exergy_destroyed_mwh", 0.0)),
        )
        for name, _low, temp in bands
    ]
    if unidentified:
        matrix = {world.id: {"unresolved": 1.0} for world in worlds}
        channel_id = f"{record_id}:F0-unresolved"
        description = "F0 record: no measurement resolves the source state"
    else:
        matrix = {world.id: {world.id: 0.9, "unresolved": 0.1} for world in worlds}
        channel_id = f"{record_id}:declared"
        description = "declared record: signal resolves the band with 0.9 confidence"
    channel = ObservationChannel(id=channel_id, matrix=matrix, description=description)
    prior = {world.id: 1.0 / len(worlds) for world in worlds}
    target = max(worlds, key=lambda w: w.value).id
    projection = channel_projection(prior, {target: 1.0}, channel)
    identification = evaluate_channel_identification(
        claim="source quality is identified well enough for exergy matching",
        threshold=demand_fx,
        worlds=worlds,
        channels=[
            channel,
            ObservationChannel(id="perfect", matrix={w.id: {w.id: 1.0} for w in worlds}),
        ],
        current_channel_id=channel.id,
    )
    if unidentified:
        recommendation: Dict[str, object] = {
            "action": "measure_source_state",
            "target": "source temperature, phase or ore grade",
            "reason": "F0: the source states no physical state, so no channel identifies it",
            "expected_information_gain_nats": projection.hidden_residual_nats,
            "priority": "high" if record.get("exergy_destroyed_mwh") else "medium",
        }
    else:
        recommendation = {
            "action": "none",
            "target": "",
            "reason": "declared physical state already supports identification",
            "expected_information_gain_nats": projection.hidden_residual_nats,
            "priority": "low",
        }
    account = build_real_value_account(
        id=f"{record_id}:ledger",
        label=f"Ledger record {record_id}",
        account_type="asset_state",
        affected_party=str(record.get("affected_party", "physical_economy")),
        unit=str(record.get("unit", "MWh")),
        fidelity_tier=fidelity,
        dimensions={
            "exergy_capacity_mwh_ex": float(record.get("accessible_exergy_mwh", 0.0)),
            "material_circularity_mwh_ex": float(record.get("material_circularity_mwh", 0.0)),
        },
        protected_threshold_met=record.get("protected_threshold_met"),  # type: ignore[arg-type]
        notes=[f"temperature_basis={temperature_basis}"],
    )
    return LedgerInterop(
        record_id=record_id,
        fidelity_tier=fidelity,
        unidentified=unidentified,
        account=account,
        channel=channel,
        projection=projection,
        identification=identification,
        measurement_recommendation=recommendation,
    )
