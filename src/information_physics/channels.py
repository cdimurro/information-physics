"""Finite observation channels and the Data Processing Inequality.

A channel is the physical bottleneck between a world state and what an observer
can actually record. Coarse observations can never *increase* distinguishability,
so the information a channel destroys is a measurable quantity rather than a
modelling assumption.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple


class ChannelError(ValueError):
    """Raised for malformed distributions or stochastic matrices."""


NAT_TO_BIT = 1.0 / math.log(2.0)


def _normalize(distribution: Mapping[str, float], what: str) -> Dict[str, float]:
    if not distribution:
        raise ChannelError(f"{what} must have at least one outcome")
    cleaned: Dict[str, float] = {}
    for key, value in distribution.items():
        mass = float(value)
        if not math.isfinite(mass) or mass < 0.0:
            raise ChannelError(f"{what}[{key!r}] must be a finite non-negative mass, got {value!r}")
        cleaned[str(key)] = mass
    total = math.fsum(cleaned.values())
    if total <= 0.0:
        raise ChannelError(f"{what} must carry positive total mass")
    return {key: mass / total for key, mass in cleaned.items()}


def relative_entropy(p: Mapping[str, float], q: Mapping[str, float]) -> float:
    """Kullback-Leibler divergence ``D(p || q)`` in nats."""
    p_norm = _normalize(p, "p")
    q_norm = _normalize(q, "q")
    terms: List[float] = []
    for key, p_mass in p_norm.items():
        if p_mass == 0.0:
            continue
        q_mass = q_norm.get(key, 0.0)
        if q_mass <= 0.0:
            # p assigns mass where q assigns none: the divergence is infinite.
            return math.inf
        terms.append(p_mass * math.log(p_mass / q_mass))
    return max(0.0, math.fsum(terms))


def relative_entropy_bits(p: Mapping[str, float], q: Mapping[str, float]) -> float:
    """Kullback-Leibler divergence ``D(p || q)`` in bits."""
    return relative_entropy(p, q) * NAT_TO_BIT


def shannon_entropy(p: Mapping[str, float]) -> float:
    """Shannon entropy in nats."""
    return -math.fsum(mass * math.log(mass) for mass in _normalize(p, "p").values() if mass > 0.0)


@dataclass(frozen=True)
class ObservationChannel:
    """Row-stochastic map ``M[world][signal] = P(signal | world)``."""

    id: str
    matrix: Mapping[str, Mapping[str, float]]
    description: str = ""
    cost: float = 0.0

    def __post_init__(self) -> None:
        if not self.matrix:
            raise ChannelError("channel matrix must contain at least one world")
        if not math.isfinite(self.cost) or self.cost < 0.0:
            raise ChannelError("channel cost must be finite and non-negative")
        rows: Dict[str, Dict[str, float]] = {}
        signals = set()
        for world, row in self.matrix.items():
            if not row:
                raise ChannelError(f"world {world!r} has no signal row")
            clean: Dict[str, float] = {}
            for signal, probability in row.items():
                value = float(probability)
                if not math.isfinite(value) or value < 0.0:
                    raise ChannelError(
                        f"P({signal!r} | {world!r}) must be finite and non-negative, "
                        f"got {probability!r}"
                    )
                clean[str(signal)] = value
                signals.add(str(signal))
            total = math.fsum(clean.values())
            if abs(total - 1.0) > 1e-9:
                raise ChannelError(f"row {world!r} is not stochastic: sums to {total!r}")
            rows[str(world)] = {key: value / total for key, value in clean.items()}
        object.__setattr__(self, "matrix", rows)
        object.__setattr__(self, "signals", tuple(sorted(signals)))

    @property
    def worlds(self) -> Tuple[str, ...]:
        return tuple(sorted(self.matrix))

    def push_forward(self, distribution: Mapping[str, float]) -> Dict[str, float]:
        """Apply the channel to a world distribution, returning the signal law."""
        source = _normalize(distribution, "distribution")
        out: Dict[str, float] = {signal: 0.0 for signal in self.signals}
        for world, mass in source.items():
            if mass == 0.0:
                continue
            if world not in self.matrix:
                raise ChannelError(
                    f"distribution names world {world!r} absent from channel {self.id!r}"
                )
            for signal, probability in self.matrix[world].items():
                out[signal] += mass * probability
        return _normalize(out, "pushed-forward signal law")

    def signal_support(self, worlds: Iterable[str]) -> Tuple[str, ...]:
        """Signals reachable with positive probability from any of ``worlds``."""
        reachable = set()
        for world in worlds:
            if world not in self.matrix:
                raise ChannelError(f"unknown world {world!r} for channel {self.id!r}")
            reachable.update(signal for signal, p in self.matrix[world].items() if p > 0.0)
        return tuple(sorted(reachable))

    def possible_worlds(self, signals: Sequence[str]) -> Tuple[str, ...]:
        """Worlds that could have produced any of the observed ``signals``."""
        observed = set(signals)
        return tuple(
            sorted(
                world
                for world, row in self.matrix.items()
                if any(p > 0.0 for signal, p in row.items() if signal in observed)
            )
        )

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "description": self.description,
            "cost": self.cost,
            "signals": list(self.signals),
            "matrix": {world: dict(row) for world, row in sorted(self.matrix.items())},
        }


@dataclass(frozen=True)
class ChannelProjection:
    """How much distinguishability survives the observation bottleneck."""

    channel_id: str
    full_kl_nats: float
    visible_kl_nats: float
    hidden_residual_nats: float
    information_retention_ratio: float
    data_processing_inequality_holds: bool
    full_kl_bits: float
    visible_kl_bits: float

    def to_dict(self) -> Dict[str, object]:
        return {
            "channel_id": self.channel_id,
            "full_kl_nats": self.full_kl_nats,
            "visible_kl_nats": self.visible_kl_nats,
            "hidden_residual_nats": self.hidden_residual_nats,
            "information_retention_ratio": self.information_retention_ratio,
            "data_processing_inequality_holds": self.data_processing_inequality_holds,
            "full_kl_bits": self.full_kl_bits,
            "visible_kl_bits": self.visible_kl_bits,
        }


def channel_projection(
    p: Mapping[str, float],
    q: Mapping[str, float],
    channel: ObservationChannel,
    *,
    tolerance: float = 1e-9,
    impossible_kl_nats: float = 1e6,
) -> ChannelProjection:
    """Project two world distributions through ``channel`` and audit the DPI.

    ``hidden_residual_nats`` is the distinguishability the channel destroys: how
    much more informative a perfect observation would be. An infinite divergence
    (disjoint support) is reported as ``impossible_kl_nats`` so that results stay
    serializable; compare against that sentinel before trusting a value.
    """
    full = min(relative_entropy(p, q), impossible_kl_nats)
    visible = min(
        relative_entropy(channel.push_forward(p), channel.push_forward(q)), impossible_kl_nats
    )
    residual = max(0.0, full - visible)
    retention = 0.0 if full <= tolerance else min(1.0, visible / full)
    return ChannelProjection(
        channel_id=channel.id,
        full_kl_nats=full,
        visible_kl_nats=visible,
        hidden_residual_nats=residual,
        information_retention_ratio=retention,
        data_processing_inequality_holds=visible <= full + tolerance,
        full_kl_bits=full * NAT_TO_BIT,
        visible_kl_bits=visible * NAT_TO_BIT,
    )


def blind_channel(
    world_ids: Sequence[str],
    *,
    id: str = "blind",
    description: str = "coarse disclosure that does not distinguish physical states",
    cost: float = 0.0,
    signal: str = "unresolved",
) -> ObservationChannel:
    """Build an uninformative F0 channel mapping every world to one signal."""
    if not world_ids:
        raise ChannelError("at least one world id is required")
    return ObservationChannel(
        id=id,
        description=description,
        cost=cost,
        matrix={str(w): {signal: 1.0} for w in world_ids},
    )


def perfect_channel(
    world_ids: Sequence[str],
    *,
    id: str = "perfect_observation",
    description: str = "ideal noiseless measurement identifying every world",
    cost: float = 0.0,
) -> ObservationChannel:
    """Build a noiseless identity channel over ``world_ids``."""
    if not world_ids:
        raise ChannelError("at least one world id is required")
    return ObservationChannel(
        id=id,
        description=description,
        cost=cost,
        matrix={str(w): {str(w): 1.0} for w in world_ids},
    )


def binary_sensor_channel(
    id: str,
    positive_worlds: Sequence[str],
    negative_worlds: Sequence[str],
    *,
    sensitivity: float,
    specificity: float,
    cost: float = 0.0,
    description: str = "",
    positive_signal: str = "positive",
    negative_signal: str = "negative",
) -> ObservationChannel:
    """Build a binary inspection/assay channel from sensitivity and specificity."""
    if not positive_worlds or not negative_worlds:
        raise ChannelError("both positive_worlds and negative_worlds must be non-empty")
    if set(positive_worlds) & set(negative_worlds):
        raise ChannelError("positive_worlds and negative_worlds must be disjoint")
    for label, rate in (("sensitivity", sensitivity), ("specificity", specificity)):
        if not math.isfinite(rate) or rate < 0.0 or rate > 1.0:
            raise ChannelError(f"{label} must be in [0, 1], got {rate!r}")
    matrix: Dict[str, Dict[str, float]] = {}
    for w in positive_worlds:
        matrix[str(w)] = {positive_signal: sensitivity, negative_signal: 1.0 - sensitivity}
    for w in negative_worlds:
        matrix[str(w)] = {negative_signal: specificity, positive_signal: 1.0 - specificity}
    return ObservationChannel(id=id, matrix=matrix, description=description, cost=cost)
