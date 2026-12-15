"""Physical truth -> finite observation -> identified set -> value of information.

An observation channel never reveals the world; it reveals a signal compatible
with several physical states. This module computes which worlds remain possible,
what that implies for an asset or commodity claim, whether non-compensatory
guardrails hold, and what a better measurement is worth.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from .channels import ChannelError, ObservationChannel

STATUSES = ("supported", "not_supported", "inconclusive", "unidentified")
CLAIM_RELATIONS = ("at_least", "at_most")


@dataclass(frozen=True)
class WorldState:
    """One hypothesis about physical state, with its net value and safeguard."""

    id: str
    description: str
    value: float
    probability: Optional[float] = None
    protected_requirement_met: Optional[bool] = True
    exergy_destroyed_mwh: Optional[float] = None

    def __post_init__(self) -> None:
        if self.probability is not None and (
            not math.isfinite(self.probability) or self.probability < 0.0
        ):
            raise ValueError(f"world {self.id!r}: probability must be finite and non-negative")


@dataclass(frozen=True)
class SignalLikelihood:
    """``P(signal | world)`` for a single signal, used to assemble channels."""

    signal_id: str
    likelihoods_by_world: Mapping[str, float]

    def __post_init__(self) -> None:
        for world, likelihood in self.likelihoods_by_world.items():
            if not math.isfinite(likelihood) or likelihood < 0.0:
                raise ValueError(
                    f"P({self.signal_id!r} | {world!r}) must be finite and non-negative"
                )


@dataclass(frozen=True)
class ChannelSpec:
    """A candidate measurement: what it can emit and what it costs to deploy."""

    id: str
    description: str
    cost: float
    signals: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not math.isfinite(self.cost) or self.cost < 0.0:
            raise ValueError(f"channel {self.id!r}: cost must be finite and non-negative")


@dataclass(frozen=True)
class SignalIdentification:
    signal_id: str
    possible_world_ids: Tuple[str, ...]
    identified_interval: Tuple[float, float]
    claim_status: str
    protected_requirement_met: bool


@dataclass(frozen=True)
class IdentificationResult:
    channel_id: str
    claim: str
    threshold: float
    identified_world_ids: Tuple[str, ...]
    identified_value_interval: Tuple[float, float]
    claim_status: str
    protected_requirement_met: bool
    go_permitted: bool
    signal_identifications: Tuple[SignalIdentification, ...]
    prior_expected_value: float
    evpi: float
    evsi: float
    net_value_of_information: float
    net_gain_over_current_channel: float
    ranked_measurements: Tuple[Dict[str, object], ...] = field(default_factory=tuple)
    relation: str = "at_least"

    def to_dict(self) -> Dict[str, object]:
        return {
            "channel_id": self.channel_id,
            "claim": self.claim,
            "relation": self.relation,
            "threshold": self.threshold,
            "identified_world_ids": list(self.identified_world_ids),
            "identified_value_interval": list(self.identified_value_interval),
            "claim_status": self.claim_status,
            "protected_requirement_met": self.protected_requirement_met,
            "go_permitted": self.go_permitted,
            "signal_identifications": [
                {
                    "signal_id": s.signal_id,
                    "possible_world_ids": list(s.possible_world_ids),
                    "identified_interval": list(s.identified_interval),
                    "claim_status": s.claim_status,
                    "protected_requirement_met": s.protected_requirement_met,
                }
                for s in self.signal_identifications
            ],
            "prior_expected_value": self.prior_expected_value,
            "evpi": self.evpi,
            "evsi": self.evsi,
            "net_value_of_information": self.net_value_of_information,
            "net_gain_over_current_channel": self.net_gain_over_current_channel,
            "ranked_measurements": [dict(item) for item in self.ranked_measurements],
        }


def _world_index(worlds: Sequence[WorldState]) -> Dict[str, WorldState]:
    index: Dict[str, WorldState] = {}
    for world in worlds:
        if world.id in index:
            raise ValueError(f"duplicate world id {world.id!r}")
        index[world.id] = world
    return index


def _prior(worlds: Sequence[WorldState]) -> Dict[str, float]:
    raw = {w.id: (1.0 if w.probability is None else float(w.probability)) for w in worlds}
    total = math.fsum(raw.values())
    if total <= 0.0:
        raise ValueError("worlds must carry positive total prior probability")
    return {key: value / total for key, value in raw.items()}


def _channel_matrix(
    channel: ObservationChannel, worlds: Sequence[WorldState]
) -> ObservationChannel:
    missing = [w.id for w in worlds if w.id not in channel.matrix]
    if missing:
        raise ChannelError(f"channel {channel.id!r} omits worlds {missing}")
    return channel


def _interval(values: Sequence[float]) -> Tuple[float, float]:
    return (min(values), max(values))


def _status(
    interval: Tuple[float, float], threshold: float, all_worlds: int, possible: int, relation: str
) -> str:
    low, high = interval
    if relation == "at_least":
        if low >= threshold:
            return "supported"
        if high < threshold:
            return "not_supported"
    else:
        if high <= threshold:
            return "supported"
        if low > threshold:
            return "not_supported"
    return "unidentified" if possible >= all_worlds else "inconclusive"


def _permitted(index: Mapping[str, WorldState], world_ids: Sequence[str]) -> bool:
    return all(index[wid].protected_requirement_met for wid in world_ids)


def _aggregate(statuses: Sequence[str]) -> str:
    unique = set(statuses)
    for unanimous in ("supported", "not_supported", "unidentified"):
        if unique == {unanimous}:
            return unanimous
    return "inconclusive"


def _best_payoff(index: Mapping[str, WorldState], posterior: Mapping[str, float]) -> float:
    if not _permitted(index, tuple(posterior)):
        return 0.0
    return max(0.0, math.fsum(p * index[wid].value for wid, p in posterior.items()))


def _perfect_information_value(
    index: Mapping[str, WorldState], prior: Mapping[str, float]
) -> float:
    return math.fsum(
        p * (max(index[wid].value, 0.0) if index[wid].protected_requirement_met else 0.0)
        for wid, p in prior.items()
    )


def _expected_value_of_sample(
    channel: ObservationChannel,
    index: Mapping[str, WorldState],
    prior: Mapping[str, float],
) -> float:
    signal_law = channel.push_forward(prior)
    total = 0.0
    for signal, signal_probability in signal_law.items():
        if signal_probability <= 0.0:
            continue
        support = channel.possible_worlds([signal])
        posterior = {wid: prior[wid] * channel.matrix[wid][signal] for wid in support}
        mass = math.fsum(posterior.values())
        if mass <= 0.0:
            continue
        posterior = {wid: value / mass for wid, value in posterior.items()}
        total += signal_probability * _best_payoff(index, posterior)
    return total


def evaluate_channel_identification(
    claim: str,
    threshold: float,
    worlds: Sequence[WorldState],
    channels: Sequence[ObservationChannel],
    current_channel_id: str,
    *,
    relation: str = "at_least",
) -> IdentificationResult:
    """Identify a claim through finite channels and price the next measurement."""
    if relation not in CLAIM_RELATIONS:
        raise ValueError(f"relation must be one of {CLAIM_RELATIONS}, got {relation!r}")
    if not worlds:
        raise ValueError("at least one world is required")
    index = _world_index(worlds)
    prior = _prior(worlds)
    by_id = {channel.id: _channel_matrix(channel, worlds) for channel in channels}
    if current_channel_id not in by_id:
        raise ValueError(f"current channel {current_channel_id!r} is not among the candidates")
    current = by_id[current_channel_id]
    current_signals = current.signal_support(tuple(index))
    current_support = {signal: current.possible_worlds([signal]) for signal in current_signals}
    identified = sorted({wid for support in current_support.values() for wid in support})
    interval = _interval([index[wid].value for wid in identified])
    protected = _permitted(index, identified)
    signal_identifications = tuple(
        SignalIdentification(
            signal_id=sig,
            possible_world_ids=sup,
            identified_interval=(iv := _interval([index[w].value for w in sup])),
            claim_status=_status(iv, threshold, len(index), len(sup), relation),
            protected_requirement_met=_permitted(index, sup),
        )
        for sig, sup in sorted(current_support.items())
    )
    status = _aggregate([item.claim_status for item in signal_identifications])
    prior_expected = _best_payoff(index, prior)
    evpi = max(0.0, _perfect_information_value(index, prior) - prior_expected)
    current_evsi = max(0.0, _expected_value_of_sample(current, index, prior) - prior_expected)
    current_net = current_evsi - current.cost
    rankings: List[Dict[str, object]] = []
    for channel in by_id.values():
        evsi = max(0.0, _expected_value_of_sample(channel, index, prior) - prior_expected)
        net = evsi - channel.cost
        rankings.append(
            {
                "channel_id": channel.id,
                "description": channel.description,
                "evsi": evsi,
                "cost": channel.cost,
                "net_value_of_information": net,
                "net_gain_over_current_channel": net - current_net,
            }
        )
    rankings.sort(
        key=lambda item: (-float(item["net_value_of_information"]), str(item["channel_id"]))
    )
    best = rankings[0]
    return IdentificationResult(
        channel_id=current.id,
        claim=claim,
        relation=relation,
        threshold=threshold,
        identified_world_ids=tuple(identified),
        identified_value_interval=interval,
        claim_status=status,
        protected_requirement_met=protected,
        go_permitted=protected and status == "supported",
        signal_identifications=signal_identifications,
        prior_expected_value=prior_expected,
        evpi=evpi,
        evsi=current_evsi,
        net_value_of_information=current_net,
        net_gain_over_current_channel=float(best["net_gain_over_current_channel"]),
        ranked_measurements=tuple(rankings),
    )
