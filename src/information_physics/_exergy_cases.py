"""Case-builder helpers for the Exergy Lab companion bridge."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

from ._exergy_math import CANONICAL_SINK_C, entropy_from_exergy
from .model import normalize_limit_status


class BridgeError(ValueError):
    """Raised when an upstream Exergy Lab payload lacks required fields."""


def req_num(payload: Mapping[str, Any], key: str, default: Optional[float] = None) -> float:
    raw = payload.get(key, default)
    if raw is None:
        raise BridgeError(f"missing numeric field {key!r}")
    val = float(raw)
    if not math.isfinite(val):
        raise BridgeError(f"field {key!r} must be finite, got {raw!r}")
    return val


def exergy_real_entries(avoided_mwh: float, sink_c: float, fidelity: str) -> List[Dict[str, Any]]:
    ent = entropy_from_exergy(avoided_mwh, sink_c)
    return [
        {
            "metric": "exergy_destruction_avoided",
            "amount": round(avoided_mwh, 6),
            "unit": "MWh_ex",
            "fidelity": fidelity,
            "direction": "higher_is_better",
        },
        {
            "metric": "entropy_generation_avoided",
            "amount": round(ent, 6),
            "unit": "MJ/K",
            "fidelity": fidelity,
            "direction": "higher_is_better",
        },
    ]


_IMPERATIVE_REQUIRED = (
    "capex_currency",
    "gross_savings_low_currency",
    "gross_savings_high_currency",
    "avoided_exergy_low_mwh_ex",
    "avoided_exergy_high_mwh_ex",
    "audit_cost_currency",
)


def from_imperative_result(
    result: Mapping[str, Any],
    *,
    currency: str = "USD",
    sink_c: float = CANONICAL_SINK_C,
) -> Dict[str, Any]:
    """Convert an exergy-imperative screening result into a v1.1 Case.

    Economics and exergy figures must be supplied. A missing ``permit_status``
    stays ``unverified``, which blocks the project until someone checks it.
    """
    missing = [key for key in _IMPERATIVE_REQUIRED if result.get(key) is None]
    if missing:
        raise BridgeError(f"imperative result is missing {missing}; supply real values")
    case_id = str(result.get("id") or result.get("project_id") or "imperative-case")
    capex = req_num(result, "capex_currency")
    gross_lo = req_num(result, "gross_savings_low_currency")
    gross_hi = req_num(result, "gross_savings_high_currency")
    ex_lo = max(0.0, req_num(result, "avoided_exergy_low_mwh_ex"))
    ex_hi = max(0.0, req_num(result, "avoided_exergy_high_mwh_ex"))
    audit_cost = req_num(result, "audit_cost_currency")
    permit_st = normalize_limit_status(result.get("permit_status"), "permit_status")

    def _vec(gross: float, ex: float) -> List[Dict[str, Any]]:
        return [
            {
                "party": "facility_operator",
                "kind": "change",
                "capture": {
                    "amount": gross,
                    "currency": currency,
                    "mechanism": "energy_savings",
                },
                "real": exergy_real_entries(ex, sink_c, "F1"),
            }
        ]

    return {
        "id": case_id,
        "title": str(result.get("title") or f"Exergy Imperative Case ({case_id})"),
        "currency": currency,
        "horizon": str(result.get("horizon") or "project"),
        "decision_party": "facility_operator",
        "case_limits": {"permit_approved": permit_st},
        "assumptions": [
            "Recovery prior: 45% low, 55% high.",
            "The meter campaign identifies the recovery level with 95% accuracy.",
            "Savings and exergy figures are screening estimates (F1).",
        ],
        "worlds": [
            {"id": "low_recovery", "probability": 0.45, "fidelity": "F1"},
            {"id": "high_recovery", "probability": 0.55, "fidelity": "F1"},
        ],
        "current_channel": {
            "id": "f0_screening",
            "kind": "current",
            "observes": {"mode": "blind"},
        },
        "candidate_channels": [
            {
                "id": "engineering_meter_campaign",
                "kind": "candidate",
                "cost": {"amount": audit_cost, "currency": currency},
                "observes": {"mode": "accuracy", "value": 0.95},
            }
        ],
        "actions": [
            {
                "id": "defer",
                "is_baseline": True,
                "capital": 0.0,
                "outcomes_by_world": {"low_recovery": [], "high_recovery": []},
            },
            {
                "id": "deploy_project",
                "capital": capex,
                "outcomes_by_world": {
                    "low_recovery": _vec(gross_lo, ex_lo),
                    "high_recovery": _vec(gross_hi, ex_hi),
                },
            },
        ],
    }


def exergy_measurement_case(
    *,
    case_id: str,
    avoided_exergy_by_world_mwh_ex: Mapping[str, float],
    exergy_price_per_mwh: float,
    intervention_capital: float,
    candidate_sensors: Sequence[Mapping[str, Any]],
    prior_by_world: Optional[Mapping[str, float]] = None,
    currency: str = "USD",
    sink_c: float = CANONICAL_SINK_C,
) -> Dict[str, Any]:
    """Build a v1.1 Case for pure exergy measurement economics."""
    if not avoided_exergy_by_world_mwh_ex:
        raise BridgeError("avoided_exergy_by_world_mwh_ex must be non-empty")
    worlds: List[Dict[str, Any]] = []
    outcomes: Dict[str, List[Dict[str, Any]]] = {}
    for wid, ex_mwh in avoided_exergy_by_world_mwh_ex.items():
        w_dict: Dict[str, Any] = {"id": wid, "fidelity": "F0"}
        if prior_by_world is not None:
            w_dict["probability"] = float(prior_by_world[wid])
        worlds.append(w_dict)
        gross = round(float(ex_mwh) * float(exergy_price_per_mwh), 6)
        outcomes[wid] = [
            {
                "party": "operator",
                "kind": "change",
                "capture": {
                    "amount": gross,
                    "currency": currency,
                    "mechanism": "avoided_exergy_value",
                },
                "real": exergy_real_entries(float(ex_mwh), sink_c, "F1"),
            }
        ]
    return {
        "id": case_id,
        "title": f"Exergy Measurement Economics ({case_id})",
        "currency": currency,
        "horizon": "project",
        "decision_party": "operator",
        "worlds": worlds,
        "current_channel": {"id": "f0_blind", "kind": "current", "observes": {"mode": "blind"}},
        "candidate_channels": [dict(s) for s in candidate_sensors],
        "actions": [
            {
                "id": "do_nothing",
                "is_baseline": True,
                "capital": 0.0,
                "outcomes_by_world": {w: [] for w in avoided_exergy_by_world_mwh_ex},
            },
            {
                "id": "intervene",
                "capital": float(intervention_capital),
                "outcomes_by_world": outcomes,
            },
        ],
    }
