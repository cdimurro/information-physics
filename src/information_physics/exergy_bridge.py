"""Companion bridge to the Exergy Lab stack (Layers 2-4 -> Layer 5 v1.1 primitives).

All thermodynamic helpers (T0 = 20.0 C, MWh_ex, MJ/K) live strictly here and in
``_exergy_math.py`` / ``_exergy_cases.py``, keeping core v1.1 primitives completely
domain-agnostic. ``F0`` states are preserved honestly as ``{"mode": "blind"}`` channels.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from ._exergy_cases import (
    BridgeError,
    exergy_measurement_case,
    exergy_real_entries,
    from_imperative_result,
    req_num,
)
from ._exergy_math import (
    CANONICAL_SINK_C,
    SINK_K_OFFSET,
    breakeven_exergy_price,
    carnot_factor,
    entropy_from_exergy,
    exergy_cost_from_currency,
)
from .model import CaptureSpec, Quantity, RealEntry, ValueVector, normalize_limit_status

__all__ = [
    "BridgeError",
    "CANONICAL_SINK_C",
    "SINK_K_OFFSET",
    "breakeven_exergy_price",
    "carnot_factor",
    "entropy_from_exergy",
    "exergy_cost_from_currency",
    "exergy_measurement_case",
    "from_exergy_ledger_record",
    "from_exergy_match",
    "from_imperative_result",
]


def from_exergy_match(match: Mapping[str, Any]) -> ValueVector:
    """Convert an Exergy Match payload into a native-unit Two-Ledger ValueVector."""
    sink_c = req_num(match, "sink_c", CANONICAL_SINK_C)
    avoided = match.get("exergy_destruction_avoided_mwh")
    if avoided is None:
        # Exergy Ledger's match_symbiosis uses this name for the same quantity.
        avoided = match.get("exergy_destroyed_avoided_mwh")
    if avoided is None and "exergy_destroyed_before_mwh" in match:
        avoided = req_num(match, "exergy_destroyed_before_mwh") - req_num(
            match, "exergy_destroyed_after_mwh"
        )
    if avoided is None:
        raise BridgeError(
            "match must supply exergy_destruction_avoided_mwh, "
            "exergy_destroyed_avoided_mwh or before/after destruction"
        )
    avoided_mwh = max(0.0, float(avoided))
    ent = entropy_from_exergy(avoided_mwh, sink_c)
    fidelity = str(match.get("fidelity_tier") or match.get("fidelity") or "F0")
    party = str(match.get("affected_party") or match.get("party") or "biosphere_and_society")
    currency = str(match.get("currency") or "USD")
    capture: Optional[CaptureSpec] = None
    if match.get("financial_savings_currency") is not None:
        amt = req_num(match, "financial_savings_currency")
        capture = CaptureSpec(
            amount=Quantity(low=amt, high=amt, is_interval=False),
            currency=currency,
            mechanism="exergy_match_savings",
        )
    limits: Dict[str, str] = {}
    if "protected_threshold_met" in match:
        limits["protected_threshold"] = normalize_limit_status(
            match["protected_threshold_met"], "protected_threshold"
        )
    notes = [f"canonical sink T0 = {sink_c:g} C"]
    if match.get("source_fx") is not None and match.get("demand_fx") is not None:
        notes.append(f"source fx={match['source_fx']} matched to demand fx={match['demand_fx']}")
    return ValueVector(
        party=party,
        kind="change",
        baseline=str(match.get("baseline") or "unmatched_status_quo"),
        period=str(match.get("period") or "annual"),
        capture=capture,
        real=(
            RealEntry(
                "exergy_destruction_avoided",
                Quantity(avoided_mwh, avoided_mwh, False),
                "MWh_ex",
                fidelity,
                "higher_is_better",
            ),
            RealEntry(
                "entropy_generation_avoided",
                Quantity(ent, ent, False),
                "MJ/K",
                fidelity,
                "higher_is_better",
            ),
        ),
        limits=limits,
        notes=tuple(notes),
    )


_UNKNOWN_BANDS = [("cold_150C", 150.0), ("warm_300C", 300.0), ("hot_600C", 600.0)]
_ENERGY_KEYS = ("thermal_energy_mwh", "energy_mwh", "exergy_destroyed_mwh")


def _temp_bands(record: Mapping[str, Any]) -> Tuple[List[Tuple[str, float]], bool, str]:
    """Candidate source temperatures, whether the record stated one, and the assumption made."""
    lo, hi = record.get("source_c_min"), record.get("source_c_max")
    src = record.get("source_c")
    if record.get("temperature_basis") != "not_stated":
        if lo is not None and hi is not None and float(lo) < float(hi):
            a, b = float(lo), float(hi)
            mid = 0.5 * (a + b)
            bands = [(f"band_{a:g}C", a), (f"band_{mid:g}C", mid), (f"band_{b:g}C", b)]
            return bands, True, f"Source temperature is one of {a:g}, {mid:g} or {b:g} C."
        stated = next((t for t in (src, lo, hi) if t is not None), None)
        if stated is not None:
            v = float(stated)
            if src is None:
                note = f"Only one temperature bound was stated; screened at {v:g} C."
                return [(f"at_{v:g}C", v)], True, note
            bands = [(f"below_{v:g}C", v - 50.0), (f"at_{v:g}C", v), (f"above_{v:g}C", v + 50.0)]
            return bands, True, f"Source temperature may differ from {v:g} C by 50 C."
    note = "Source temperature not stated: screened across assumed 150, 300 and 600 C."
    return list(_UNKNOWN_BANDS), False, note


def from_exergy_ledger_record(
    record: Mapping[str, Any],
    *,
    exergy_price_per_mwh: float,
    retrofit_capital: float,
    sensor_cost: float,
    sink_c: float = CANONICAL_SINK_C,
    currency: str = "USD",
) -> Dict[str, Any]:
    """Convert an Exergy Ledger record into a v1.1 Case, preserving F0 as a blind channel."""
    record_id = str(record.get("record_id") or record.get("source_id") or "ledger-record")
    energy = next((record[k] for k in _ENERGY_KEYS if record.get(k) is not None), None)
    if energy is None:
        raise BridgeError(f"record {record_id!r} has no energy value (one of {_ENERGY_KEYS})")
    thermal_mwh = max(0.0, float(energy))
    bands, has_temperature, temperature_note = _temp_bands(record)
    # Without a stated temperature, the screened worlds are guesses, so stay blind.
    fidelity = str(record.get("fidelity_tier") or "F1") if has_temperature else "F0"
    is_f0 = fidelity == "F0"
    assumptions = [
        temperature_note,
        "40% of the heat's exergy is recovered.",
        "Heat recovery is feasible only at source temperatures of 250 C or more.",
        "The temperature audit identifies the source temperature exactly.",
    ]
    if not is_f0:
        assumptions.append("The current record identifies the temperature with 90% accuracy.")

    worlds = [
        {
            "id": wid,
            "label": f"Source temperature around {temp_c:g} C",
            "fidelity": fidelity,
            "facts": {"source_c": temp_c, "carnot_fx": round(carnot_factor(temp_c, sink_c), 6)},
        }
        for wid, temp_c in bands
    ]
    current_channel: Dict[str, Any] = (
        {"id": f"{record_id}:F0_blind", "kind": "current", "observes": {"mode": "blind"}}
        if is_f0
        else {
            "id": f"{record_id}:declared",
            "kind": "current",
            "observes": {"mode": "accuracy", "value": 0.9},
        }
    )
    outcomes: Dict[str, List[Dict[str, Any]]] = {}
    for wid, temp_c in bands:
        avoided_ex = thermal_mwh * carnot_factor(temp_c, sink_c) * 0.4
        outcomes[wid] = [
            {
                "party": "facility_operator",
                "kind": "change",
                "period": "project",
                "capture": {
                    "amount": round(avoided_ex * exergy_price_per_mwh, 6),
                    "currency": currency,
                    "mechanism": "exergy_recovery_savings",
                },
                "real": exergy_real_entries(avoided_ex, sink_c, fidelity),
                "limits": {"thermal_pinch_feasible": "pass" if temp_c >= 250.0 else "breach"},
            }
        ]
    return {
        "id": f"exergy:{record_id}",
        "title": f"Exergy Ledger Screening ({record_id})",
        "currency": currency,
        "horizon": "project",
        "decision_party": "facility_operator",
        "assumptions": assumptions,
        "worlds": worlds,
        "current_channel": current_channel,
        "candidate_channels": [
            {
                "id": "thermocouple_audit",
                "label": "Direct temperature & flow audit",
                "kind": "candidate",
                "cost": {"amount": sensor_cost, "currency": currency},
                "observes": {"mode": "partition", "groups": {wid: [wid] for wid, _ in bands}},
            }
        ],
        "actions": [
            {
                "id": "wait_baseline",
                "label": "Do not retrofit yet",
                "is_baseline": True,
                "capital": 0.0,
                "outcomes_by_world": {wid: [] for wid, _ in bands},
            },
            {
                "id": "install_heat_recovery",
                "label": "Install waste-heat recovery unit",
                "capital": retrofit_capital,
                "outcomes_by_world": outcomes,
            },
        ],
    }
