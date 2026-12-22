"""Channel, Action, Observation, LimitVerification, and Case primitives + parsers."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

from ._strict import check_channel, check_value_vector, check_world
from .model import (
    CHANNEL_KINDS,
    OBSERVATION_MODES,
    CaptureSpec,
    CaseLimitResolution,
    ChannelCost,
    Quantity,
    RealEntry,
    ResourceCost,
    ValidationError,
    ValueVector,
    World,
    finite_float,
    normalize_limit_status,
    normalize_limits,
)


@dataclass(frozen=True)
class LimitPolicy:
    """Explicit per-limit breach probability ceiling (default 0.0 = zero tolerance)."""

    max_breach_probability: float = 0.0

    def __post_init__(self) -> None:
        p = finite_float(self.max_breach_probability, "max_breach_probability")
        if not (0.0 <= p < 1.0):
            raise ValidationError(f"max_breach_probability must be in [0.0, 1.0), got {p!r}")
        object.__setattr__(self, "max_breach_probability", p)

    def to_dict(self) -> Dict[str, float]:
        return {"max_breach_probability": self.max_breach_probability}


@dataclass(frozen=True)
class Channel:
    """Observation, disclosure, inspection, or bounded-compute verification channel."""

    id: str
    observes: Mapping[str, Any]
    label: str = ""
    kind: str = "candidate"
    cost: ChannelCost = field(default_factory=ChannelCost)
    budget_units: Optional[int] = None
    resolves_case_limits: Mapping[str, CaseLimitResolution] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not str(self.id).strip():
            raise ValidationError("channel id must be non-empty")
        if self.kind not in CHANNEL_KINDS:
            raise ValidationError(f"channel kind must be one of {CHANNEL_KINDS}")
        mode = str(self.observes.get("mode", "")).strip()
        if mode not in OBSERVATION_MODES:
            raise ValidationError(
                f"channel {self.id!r}: observes.mode must be one of {OBSERVATION_MODES}"
            )
        if self.budget_units is not None:
            if isinstance(self.budget_units, bool) or not isinstance(self.budget_units, int):
                raise ValidationError("channel budget_units must be an integer")
            if self.budget_units < 0:
                raise ValidationError("channel budget_units must be >= 0")

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "id": self.id,
            "label": self.label,
            "kind": self.kind,
            "cost": self.cost.to_dict(),
            "observes": dict(self.observes),
        }
        if self.budget_units is not None:
            out["budget_units"] = self.budget_units
        if self.resolves_case_limits:
            out["resolves_case_limits"] = {
                k: v.to_dict() for k, v in sorted(self.resolves_case_limits.items())
            }
        return out


@dataclass(frozen=True)
class Action:
    """One candidate commitment or intervention across uncertain worlds."""

    id: str
    label: str = ""
    capital: float = 0.0
    is_baseline: bool = False
    limits: Mapping[str, str] = field(default_factory=dict)
    limits_by_world: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    outcomes_by_world: Mapping[str, Tuple[ValueVector, ...]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not str(self.id).strip():
            raise ValidationError("action id must be non-empty")
        cap = finite_float(self.capital, f"action {self.id!r} capital")
        if cap < 0.0:
            raise ValidationError(f"action {self.id!r} capital must be >= 0")
        object.__setattr__(self, "capital", cap)
        object.__setattr__(self, "limits", normalize_limits(self.limits))
        norm_lw = {str(w): normalize_limits(m) for w, m in self.limits_by_world.items()}
        object.__setattr__(self, "limits_by_world", norm_lw)


@dataclass(frozen=True)
class Observation:
    channel_id: str
    signal: str

    def __post_init__(self) -> None:
        if not self.channel_id.strip() or not self.signal.strip():
            raise ValidationError("observation requires non-empty channel_id and signal")


@dataclass(frozen=True)
class LimitVerification:
    limit: str
    status: str
    evidence: str = ""

    def __post_init__(self) -> None:
        if not self.limit.strip():
            raise ValidationError("limit verification requires non-empty limit name")
        st = normalize_limit_status(self.status, self.limit)
        if st == "unverified":
            raise ValidationError("limit verification status must be 'pass' or 'breach'")
        object.__setattr__(self, "status", st)


@dataclass(frozen=True)
class Case:
    """Unified v1.1 Information Physics Case consumed by evaluate_case & allocate_portfolio."""

    id: str
    title: str
    currency: str
    horizon: str
    decision_party: str
    worlds: Tuple[World, ...]
    current_channel: Channel
    candidate_channels: Tuple[Channel, ...]
    actions: Tuple[Action, ...]
    case_limits: Mapping[str, str] = field(default_factory=dict)
    limit_policies: Mapping[str, LimitPolicy] = field(default_factory=dict)
    observations: Tuple[Observation, ...] = ()
    limit_verifications: Tuple[LimitVerification, ...] = ()
    assumptions: Tuple[str, ...] = ()


def normalize_world_prior(worlds: Sequence[World]) -> Dict[str, float]:
    """Enforce all-or-nothing world probabilities and return normalized prior."""
    if not worlds:
        raise ValidationError("at least one world is required")
    seen = set()
    supplied = 0
    for w in worlds:
        if w.id in seen:
            raise ValidationError(f"duplicate world id {w.id!r}")
        seen.add(w.id)
        if w.probability is not None:
            supplied += 1
    if 0 < supplied < len(worlds):
        raise ValidationError(
            "mixed world probabilities forbidden: supply probability for every world or omit all"
        )
    if supplied == 0:
        p = 1.0 / len(worlds)
        return {w.id: p for w in worlds}
    raw = {w.id: float(w.probability or 0.0) for w in worlds}
    total = math.fsum(raw.values())
    if total <= 0.0:
        raise ValidationError("worlds must have positive total prior probability")
    prior = {wid: val / total for wid, val in raw.items()}
    if any(val > 0.0 and prior[wid] == 0.0 for wid, val in raw.items()):
        raise ValidationError("world probabilities underflow")
    return prior


def parse_world(raw: Mapping[str, Any]) -> World:
    check_world(raw)
    return World(
        id=str(raw["id"]),
        label=str(raw.get("label", "")),
        probability=raw.get("probability"),
        fidelity=str(raw.get("fidelity", "F0")),
        facts=dict(raw.get("facts") or {}),
    )


def parse_channel(raw: Mapping[str, Any], default_currency: str = "USD") -> Channel:
    check_channel(raw)
    cost_raw = raw.get("cost")
    if isinstance(cost_raw, Mapping):
        res = tuple(
            ResourceCost(metric=str(r["metric"]), amount=float(r["amount"]), unit=str(r["unit"]))
            for r in (cost_raw.get("resources") or ())
        )
        cost = ChannelCost(
            amount=float(cost_raw.get("amount", 0.0)),
            currency=str(cost_raw.get("currency", default_currency)),
            resources=res,
        )
    elif cost_raw is None:
        cost = ChannelCost(amount=0.0, currency=default_currency)
    else:
        cost = ChannelCost(amount=float(cost_raw), currency=default_currency)
    resolves: Dict[str, CaseLimitResolution] = {}
    for lname, rspec in (raw.get("resolves_case_limits") or {}).items():
        resolves[str(lname)] = CaseLimitResolution(
            limit=str(lname),
            pass_probability=float(rspec["pass_probability"]),
            pass_signal=str(rspec.get("pass_signal", f"{lname}_pass")),
            breach_signal=str(rspec.get("breach_signal", f"{lname}_breach")),
        )
    observes = raw.get("observes")
    if not isinstance(observes, Mapping):
        raise ValidationError(f"channel {raw.get('id')!r} requires an 'observes' object")
    return Channel(
        id=str(raw["id"]),
        label=str(raw.get("label", "")),
        kind=str(raw.get("kind", "candidate")),
        cost=cost,
        budget_units=raw.get("budget_units"),
        resolves_case_limits=resolves,
        observes=dict(observes),
    )


def parse_value_vector(raw: Mapping[str, Any], default_currency: str = "USD") -> ValueVector:
    check_value_vector(raw)
    cap_raw = raw.get("capture")
    capture = None
    if cap_raw is not None:
        if not isinstance(cap_raw, Mapping):
            raise ValidationError("ValueVector.capture must be an object")
        capture = CaptureSpec(
            amount=Quantity.from_raw(cap_raw["amount"], "capture.amount"),
            currency=str(cap_raw.get("currency", default_currency)),
            mechanism=str(cap_raw.get("mechanism", "")),
            basis=None if cap_raw.get("basis") is None else str(cap_raw["basis"]),
        )
    real_entries = tuple(
        RealEntry(
            metric=str(r["metric"]),
            amount=Quantity.from_raw(r["amount"], f"real.{r['metric']}.amount"),
            unit=str(r["unit"]),
            fidelity=str(r.get("fidelity", "F1")),
            direction=str(r.get("direction", "neutral")),
        )
        for r in (raw.get("real") or ())
    )
    return ValueVector(
        party=str(raw["party"]),
        kind=str(raw.get("kind", "change")),
        baseline=None if raw.get("baseline") is None else str(raw["baseline"]),
        period=None if raw.get("period") is None else str(raw["period"]),
        capture=capture,
        real=real_entries,
        limits=raw.get("limits") or {},
        notes=tuple(str(n) for n in (raw.get("notes") or ())),
    )
