"""Vector Real-Value Accounts.

Market price, financial capture and physical/ecological value are different
quantities with different units and different owners. They are stored as a
vector, never summed into one blended number, and a protected ecological or
safety requirement can never be compensated by a financial gain.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

ACCOUNT_TYPES = ("asset_state", "service_flow", "intervention_change", "mechanism_impact")
FIDELITY_TIERS = ("F0", "F1", "F2", "F3")
VALUE_DIMENSIONS = (
    "exergy_capacity_mwh_ex",
    "exergy_destruction_avoided_mwh_ex",
    "entropy_avoided_mj_per_k",
    "material_circularity_mwh_ex",
    "ecological_integrity",
    "human_health_safety",
    "resilience_optionality",
    "financial_cash_flow",
)
PROTECTED_DIMENSIONS = ("ecological_integrity", "human_health_safety")


class AccountError(ValueError):
    """Raised when an account violates the vector-account contract."""


def _check_enum(value: str, allowed: Iterable[str], what: str) -> str:
    if value not in tuple(allowed):
        raise AccountError(f"{what} must be one of {tuple(allowed)}, got {value!r}")
    return value


@dataclass(frozen=True)
class RealValueAccount:
    """A multi-dimensional, multi-party account of real value."""

    id: str
    label: str
    account_type: str
    affected_party: str
    unit: str
    fidelity_tier: str
    dimensions: Mapping[str, float] = field(default_factory=dict)
    protected_threshold_met: Optional[bool] = None
    admissible: bool = True
    inadmissibility_reasons: Tuple[str, ...] = ()
    notes: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _check_enum(self.account_type, ACCOUNT_TYPES, "account_type")
        _check_enum(self.fidelity_tier, FIDELITY_TIERS, "fidelity_tier")
        unknown = sorted(set(self.dimensions) - set(VALUE_DIMENSIONS))
        if unknown:
            raise AccountError(f"unknown value dimensions {unknown}")
        for name, value in self.dimensions.items():
            if not math.isfinite(float(value)):
                raise AccountError(f"dimension {name!r} must be finite, got {value!r}")

    def dimension(self, name: str) -> float:
        return float(self.dimensions.get(name, 0.0))

    @property
    def vector(self) -> Dict[str, float]:
        return {name: self.dimension(name) for name in VALUE_DIMENSIONS}

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "label": self.label,
            "account_type": self.account_type,
            "affected_party": self.affected_party,
            "unit": self.unit,
            "fidelity_tier": self.fidelity_tier,
            "dimensions": self.vector,
            "protected_threshold_met": self.protected_threshold_met,
            "admissible": self.admissible,
            "inadmissibility_reasons": list(self.inadmissibility_reasons),
            "notes": list(self.notes),
        }


def build_real_value_account(
    *,
    id: str,
    label: str,
    account_type: str,
    affected_party: str,
    unit: str,
    fidelity_tier: str,
    dimensions: Optional[Mapping[str, float]] = None,
    protected_threshold_met: Optional[bool] = None,
    notes: Iterable[str] = (),
) -> RealValueAccount:
    """Build an account and decide admissibility without any compensation.

    An account is admissible only when every protected requirement is verified
    to hold. Unverified (``None``) is treated exactly like a breach: absence of
    evidence is not evidence of ecological or human safety.
    """
    dims = {name: float(value) for name, value in (dimensions or {}).items()}
    reasons: List[str] = []
    if protected_threshold_met is False:
        reasons.append(
            "protected requirement breached; financial or exergy gains cannot compensate"
        )
    elif protected_threshold_met is None:
        reasons.append("protected requirement unverified; admissibility requires positive evidence")
    breached = [name for name in PROTECTED_DIMENSIONS if dims.get(name, 0.0) < 0.0]
    if breached:
        reasons.append(f"protected dimensions are negative: {breached}")
    if fidelity_tier == "F0":
        reasons.append("F0 fidelity: physical state not stated by the source")
    return RealValueAccount(
        id=id,
        label=label,
        account_type=account_type,
        affected_party=affected_party,
        unit=unit,
        fidelity_tier=fidelity_tier,
        dimensions=dims,
        protected_threshold_met=protected_threshold_met,
        admissible=not reasons,
        inadmissibility_reasons=tuple(reasons),
        notes=tuple(notes),
    )


def account_portfolio_summary(accounts: Iterable[RealValueAccount]) -> Dict[str, object]:
    """Aggregate accounts per dimension per party, never across parties."""
    by_party: Dict[str, Dict[str, float]] = {}
    admissible = 0
    total = 0
    for account in accounts:
        total += 1
        admissible += 1 if account.admissible else 0
        bucket = by_party.setdefault(
            account.affected_party, {name: 0.0 for name in VALUE_DIMENSIONS}
        )
        for name in VALUE_DIMENSIONS:
            bucket[name] += account.dimension(name)
    return {
        "account_count": total,
        "admissible_count": admissible,
        "inadmissible_count": total - admissible,
        "vectors_by_party": {
            party: dict(sorted(vec.items())) for party, vec in sorted(by_party.items())
        },
        "note": "dimensions are reported per party; they are never blended into one scalar",
    }
