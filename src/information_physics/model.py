"""Unified v1.1 core data model: World, Channel, ValueVector, Action, Case.

Zero energy-specific fields live in this kernel. Open native units support any
physical, ecological, human, operational, or financial valuation domain.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Tuple

LIMIT_STATUSES: Tuple[str, ...] = ("pass", "breach", "unverified")
FIDELITY_TIERS: Tuple[str, ...] = ("F0", "F1", "F2", "F3")
VECTOR_KINDS: Tuple[str, ...] = ("stock", "flow", "change")
DIRECTIONS: Tuple[str, ...] = ("higher_is_better", "lower_is_better", "neutral")
CHANNEL_KINDS: Tuple[str, ...] = ("current", "candidate", "compute_rung")
OBSERVATION_MODES: Tuple[str, ...] = ("blind", "partition", "accuracy", "matrix")


class ValidationError(ValueError):
    """Raised when a v1.1 primitive violates schema or mathematical invariants."""


class EvidenceContradictionError(ValidationError):
    """Raised when an observation has zero likelihood under the current prior."""


def finite_float(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{name} must be a finite number, got {value!r}")
    num = float(value)
    if not math.isfinite(num):
        raise ValidationError(f"{name} must be finite, got {value!r}")
    return num


def normalize_limit_status(value: Any, name: str) -> str:
    if value is True or value == "pass":
        return "pass"
    if value is False or value == "breach":
        return "breach"
    if value is None or value == "unverified":
        return "unverified"
    raise ValidationError(
        f"limit {name!r} must be 'pass', 'breach', 'unverified' (or bool/null), got {value!r}"
    )


def normalize_limits(raw: Optional[Mapping[str, Any]]) -> Dict[str, str]:
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ValidationError(f"limits must be an object of name to status, got {raw!r}")
    out: Dict[str, str] = {}
    for key, val in raw.items():
        name = str(key).strip()
        if not name:
            raise ValidationError("limit names must be non-empty strings")
        out[name] = normalize_limit_status(val, name)
    return dict(sorted(out.items()))


@dataclass(frozen=True)
class Quantity:
    """Exact scalar or conservative [low, high] interval."""

    low: float
    high: float
    is_interval: bool = False

    def __post_init__(self) -> None:
        low = finite_float(self.low, "quantity.low")
        high = finite_float(self.high, "quantity.high")
        if low > high:
            raise ValidationError(f"quantity low ({low}) must be <= high ({high})")
        object.__setattr__(self, "low", low)
        object.__setattr__(self, "high", high)

    @classmethod
    def from_raw(cls, raw: Any, name: str = "amount") -> "Quantity":
        if isinstance(raw, cls):
            return raw
        if isinstance(raw, Mapping):
            if "low" not in raw or "high" not in raw:
                raise ValidationError(f"{name} interval requires 'low' and 'high'")
            extra = sorted(str(k) for k in raw if k not in ("low", "high"))
            if extra:
                raise ValidationError(
                    f"{name} interval has unrecognized field(s) {extra}; allowed: ['high', 'low']"
                )
            low = finite_float(raw["low"], f"{name}.low")
            high = finite_float(raw["high"], f"{name}.high")
            return cls(low=low, high=high, is_interval=True)
        val = finite_float(raw, name)
        return cls(low=val, high=val, is_interval=False)

    @property
    def point(self) -> float:
        if self.is_interval and self.low != self.high:
            raise ValidationError("interval quantity has no unique point value")
        return self.low

    def to_raw(self) -> Any:
        if not self.is_interval and self.low == self.high:
            return self.low
        return {"low": self.low, "high": self.high}


@dataclass(frozen=True)
class World:
    """One plausible state of the world (state only; action limits live on actions)."""

    id: str
    label: str = ""
    probability: Optional[float] = None
    fidelity: str = "F0"
    facts: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not str(self.id).strip():
            raise ValidationError("world id must be non-empty")
        if self.fidelity not in FIDELITY_TIERS:
            raise ValidationError(f"world {self.id!r}: invalid fidelity {self.fidelity!r}")
        if self.probability is not None:
            p = finite_float(self.probability, f"world {self.id!r} probability")
            if p < 0.0:
                raise ValidationError(f"world {self.id!r}: probability must be >= 0")
            object.__setattr__(self, "probability", p)

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "id": self.id,
            "label": self.label,
            "fidelity": self.fidelity,
        }
        if self.probability is not None:
            out["probability"] = self.probability
        if self.facts:
            out["facts"] = dict(self.facts)
        return out


@dataclass(frozen=True)
class ResourceCost:
    """One native non-monetary resource consumed by running a channel."""

    metric: str
    amount: float
    unit: str

    def __post_init__(self) -> None:
        if not self.metric.strip() or not self.unit.strip():
            raise ValidationError("resource cost requires non-empty metric and unit")
        amt = finite_float(self.amount, f"resource {self.metric!r} amount")
        if amt < 0.0:
            raise ValidationError(f"resource {self.metric!r} amount must be >= 0")
        object.__setattr__(self, "amount", amt)

    def to_dict(self) -> Dict[str, Any]:
        return {"metric": self.metric, "amount": self.amount, "unit": self.unit}


@dataclass(frozen=True)
class ChannelCost:
    amount: float = 0.0
    currency: str = "USD"
    resources: Tuple[ResourceCost, ...] = ()

    def __post_init__(self) -> None:
        amt = finite_float(self.amount, "channel.cost.amount")
        if amt < 0.0:
            raise ValidationError("channel.cost.amount must be >= 0")
        object.__setattr__(self, "amount", amt)

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"amount": self.amount, "currency": self.currency}
        if self.resources:
            out["resources"] = [r.to_dict() for r in self.resources]
        return out


@dataclass(frozen=True)
class CaseLimitResolution:
    """Opt-in declaration that a channel directly verifies a named case limit."""

    limit: str
    pass_probability: float
    pass_signal: str = "pass"
    breach_signal: str = "breach"

    def __post_init__(self) -> None:
        if not self.limit.strip():
            raise ValidationError("case limit resolution requires non-empty limit name")
        p = finite_float(self.pass_probability, f"resolves_case_limits.{self.limit}")
        if not (0.0 <= p <= 1.0):
            raise ValidationError("pass_probability must be in [0, 1]")
        if not self.pass_signal.strip() or not self.breach_signal.strip():
            raise ValidationError("pass_signal and breach_signal must be non-empty")
        if self.pass_signal == self.breach_signal:
            raise ValidationError("pass_signal and breach_signal must differ")
        object.__setattr__(self, "pass_probability", p)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pass_probability": self.pass_probability,
            "pass_signal": self.pass_signal,
            "breach_signal": self.breach_signal,
        }


@dataclass(frozen=True)
class CaptureSpec:
    amount: Quantity
    currency: str = "USD"
    mechanism: str = ""
    basis: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"amount": self.amount.to_raw(), "currency": self.currency}
        if self.mechanism:
            out["mechanism"] = self.mechanism
        if self.basis is not None:
            out["basis"] = self.basis
        return out


@dataclass(frozen=True)
class RealEntry:
    metric: str
    amount: Quantity
    unit: str
    fidelity: str = "F1"
    direction: str = "neutral"

    def __post_init__(self) -> None:
        if not self.metric.strip() or not self.unit.strip():
            raise ValidationError("real entry requires non-empty metric and unit")
        if self.fidelity not in FIDELITY_TIERS:
            raise ValidationError(f"invalid fidelity tier {self.fidelity!r}")
        if self.direction not in DIRECTIONS:
            raise ValidationError(f"invalid direction {self.direction!r}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metric": self.metric,
            "amount": self.amount.to_raw(),
            "unit": self.unit,
            "fidelity": self.fidelity,
            "direction": self.direction,
        }


@dataclass(frozen=True)
class ValueVector:
    """Two-Ledger Real-Value atom separating financial capture, real effects, and limits."""

    party: str
    kind: str = "change"
    baseline: Optional[str] = None
    period: Optional[str] = None
    capture: Optional[CaptureSpec] = None
    real: Tuple[RealEntry, ...] = ()
    limits: Mapping[str, str] = field(default_factory=dict)
    notes: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.party.strip():
            raise ValidationError("ValueVector.party must be non-empty")
        if self.kind not in VECTOR_KINDS:
            raise ValidationError(f"ValueVector.kind must be one of {VECTOR_KINDS}")
        object.__setattr__(self, "limits", normalize_limits(self.limits))

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"party": self.party, "kind": self.kind}
        if self.baseline is not None:
            out["baseline"] = self.baseline
        if self.period is not None:
            out["period"] = self.period
        if self.capture is not None:
            out["capture"] = self.capture.to_dict()
        if self.real:
            out["real"] = [r.to_dict() for r in self.real]
        if self.limits:
            out["limits"] = dict(self.limits)
        if self.notes:
            out["notes"] = list(self.notes)
        return out
