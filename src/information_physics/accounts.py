"""Non-compensatory Vector Real-Value Accounts.

Financial cash flow, physical exergy capacity, avoided exergy destruction,
entropy avoided, and hard safety, compliance, or covenant guardrails belong to
different dimensions and different counterparties. They stay as separate vector
entries, never blended into one scalar, and a breached or unverified guardrail
can never be compensated by financial or energy gains.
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
PRICED_DIMENSIONS = ("financial_cash_flow",)
QUANTIFIED_PHYSICAL_DIMENSIONS = (
    "exergy_capacity_mwh_ex",
    "exergy_destruction_avoided_mwh_ex",
    "entropy_avoided_mj_per_k",
    "material_circularity_mwh_ex",
)
OPTION_DIMENSIONS = ("resilience_optionality",)


class AccountError(ValueError):
    """Raised when an account violates the vector-account contract."""


def _check_enum(value: str, allowed: Iterable[str], what: str) -> str:
    if value not in tuple(allowed):
        raise AccountError(f"{what} must be one of {tuple(allowed)}, got {value!r}")
    return value


def _normalize_guardrails(
    guardrails: Optional[Mapping[str, Optional[bool]]],
) -> Dict[str, Optional[bool]]:
    if not guardrails:
        return {}
    normalized: Dict[str, Optional[bool]] = {}
    for name, status in guardrails.items():
        key = str(name).strip()
        if not key:
            raise AccountError("guardrail names must be non-empty strings")
        if status is not None and not isinstance(status, bool):
            raise AccountError(f"guardrail {key!r} must be bool or None, got {status!r}")
        normalized[key] = status
    return normalized


@dataclass(frozen=True)
class RealValueAccount:
    """A multi-dimensional, non-compensatory physical-economic account."""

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
    currency: Optional[str] = None
    guardrails: Mapping[str, Optional[bool]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _check_enum(self.account_type, ACCOUNT_TYPES, "account_type")
        _check_enum(self.fidelity_tier, FIDELITY_TIERS, "fidelity_tier")
        unknown = sorted(set(self.dimensions) - set(VALUE_DIMENSIONS))
        if unknown:
            raise AccountError(f"unknown value dimensions {unknown}")
        for name, value in self.dimensions.items():
            if not math.isfinite(float(value)):
                raise AccountError(f"dimension {name!r} must be finite, got {value!r}")
        _normalize_guardrails(self.guardrails)

    def dimension(self, name: str) -> float:
        return float(self.dimensions.get(name, 0.0))

    @property
    def vector(self) -> Dict[str, float]:
        return {name: self.dimension(name) for name in VALUE_DIMENSIONS}

    def disclosure_summary(self) -> Dict[str, object]:
        """Separate priced capture, quantified unpriced physics, and F0 blindness."""
        priced = {k: self.dimension(k) for k in PRICED_DIMENSIONS if abs(self.dimension(k)) > 0.0}
        physical = {
            k: self.dimension(k)
            for k in QUANTIFIED_PHYSICAL_DIMENSIONS
            if abs(self.dimension(k)) > 0.0
        }
        protected = {
            k: self.dimension(k) for k in PROTECTED_DIMENSIONS if abs(self.dimension(k)) > 0.0
        }
        options = {k: self.dimension(k) for k in OPTION_DIMENSIONS if abs(self.dimension(k)) > 0.0}
        return {
            "priced_financial": priced,
            "currency": self.currency,
            "quantified_unpriced_physical": physical,
            "protected_dimensions": protected,
            "option_and_resilience": options,
            "named_guardrails": dict(sorted(self.guardrails.items())),
            "unresolved_f0": self.fidelity_tier == "F0",
            "shadow_prices_invented": False,
        }

    def to_dict(self) -> Dict[str, object]:
        payload: Dict[str, object] = {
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
        if self.currency is not None:
            payload["currency"] = self.currency
        if self.guardrails:
            payload["guardrails"] = dict(sorted(self.guardrails.items()))
        return payload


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
    currency: Optional[str] = None,
    guardrails: Optional[Mapping[str, Optional[bool]]] = None,
) -> RealValueAccount:
    """Build an account and decide admissibility without compensation.

    An account is admissible only when physical state is observed (not ``F0``)
    and every protected requirement and named guardrail is verified to hold.
    Unverified (``None``) is treated as a block: absence of evidence is not
    evidence that safety, operational, or covenant limits hold.
    """
    dims = {name: float(value) for name, value in (dimensions or {}).items()}
    checked_guardrails = _normalize_guardrails(guardrails)
    reasons: List[str] = []

    breached_named = sorted(k for k, v in checked_guardrails.items() if v is False)
    unverified_named = sorted(k for k, v in checked_guardrails.items() if v is None)
    for name in breached_named:
        reasons.append(f"guardrail breached: {name!r}; financial or exergy gains cannot compensate")
    for name in unverified_named:
        reasons.append(f"guardrail unverified: {name!r}; admissibility requires positive evidence")

    effective_protected = protected_threshold_met
    if effective_protected is None and checked_guardrails:
        if breached_named:
            effective_protected = False
        elif not unverified_named:
            effective_protected = True

    if effective_protected is False and not breached_named:
        reasons.append(
            "protected requirement breached; financial or exergy gains cannot compensate"
        )
    elif effective_protected is None and not unverified_named:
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
        protected_threshold_met=effective_protected,
        admissible=not reasons,
        inadmissibility_reasons=tuple(reasons),
        notes=tuple(notes),
        currency=currency,
        guardrails=checked_guardrails,
    )


def account_portfolio_summary(accounts: Iterable[RealValueAccount]) -> Dict[str, object]:
    """Aggregate accounts per dimension per party, never blending units or parties."""
    by_party: Dict[str, Dict[str, float]] = {}
    fidelity_counts: Dict[str, int] = {}
    blocked: List[Dict[str, object]] = []
    admissible = 0
    total = 0
    for account in accounts:
        total += 1
        admissible += 1 if account.admissible else 0
        fidelity_counts[account.fidelity_tier] = fidelity_counts.get(account.fidelity_tier, 0) + 1
        if not account.admissible:
            blocked.append(
                {
                    "id": account.id,
                    "label": account.label,
                    "affected_party": account.affected_party,
                    "fidelity_tier": account.fidelity_tier,
                    "reasons": list(account.inadmissibility_reasons),
                }
            )
        bucket = by_party.setdefault(
            account.affected_party, {name: 0.0 for name in VALUE_DIMENSIONS}
        )
        for name in VALUE_DIMENSIONS:
            bucket[name] += account.dimension(name)
    return {
        "account_count": total,
        "admissible_count": admissible,
        "inadmissible_count": total - admissible,
        "fidelity_counts": dict(sorted(fidelity_counts.items())),
        "blocked_accounts": blocked,
        "vectors_by_party": {
            party: dict(sorted(vec.items())) for party, vec in sorted(by_party.items())
        },
        "note": (
            "dimensions are reported per party in native units; priced cash flow, "
            "unpriced physical exergy/entropy, and non-compensatory guardrails are "
            "never blended into one scalar"
        ),
    }
