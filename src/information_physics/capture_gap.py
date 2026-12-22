"""Tool 4 (audit_capture_gap): Conservative interval Capture Gap and Attribution Closure."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from ._schemas_tools import AUDIT_CAPTURE_GAP_SCHEMA
from ._strict import check_fields
from .model import FIDELITY_TIERS, Quantity, ValidationError

_EPS = 1e-12
_FIELDS = AUDIT_CAPTURE_GAP_SCHEMA["properties"]


def _parse_fidelity(raw: Any, label: str) -> str:
    val = "F0" if raw is None or raw == "" else str(raw)
    if val not in FIDELITY_TIERS:
        raise ValidationError(f"{label}: fidelity must be one of {FIDELITY_TIERS}, got {raw!r}")
    return val


def _parse_side(raw: Mapping[str, Any], label: str) -> Dict[str, Any]:
    check_fields(raw, _FIELDS["capture"]["properties"], label)
    qty = Quantity.from_raw(raw.get("amount"), f"{label}.amount")
    unit = str(raw.get("unit") or raw.get("currency") or "").strip()
    if not unit:
        raise ValidationError(f"{label}: unit or currency is required")
    period = str(raw.get("period") or "").strip() or None
    basis = str(raw.get("basis") or "").strip() or None
    fidelity = _parse_fidelity(raw.get("fidelity"), label)
    exclusivity = str(raw.get("exclusivity") or "").strip() or None
    verified = raw.get("exclusivity_verified")
    if verified is not None and not isinstance(verified, bool):
        raise ValidationError(
            f"{label}.exclusivity_verified must be true or false, got {verified!r}"
        )
    return {
        "amount": qty,
        "unit": unit,
        "period": period,
        "basis": basis,
        "fidelity": fidelity,
        "exclusivity": exclusivity,
        "exclusivity_verified": verified,
    }


def _audit_gap(capture_raw: Mapping[str, Any], attr_raw: Mapping[str, Any]) -> Dict[str, Any]:
    cap = _parse_side(capture_raw, "capture")
    att = _parse_side(attr_raw, "attributed_value")
    blockers: List[str] = []

    if cap["unit"] != att["unit"]:
        blockers.append(
            f"unit mismatch: capture uses {cap['unit']!r}, attributed uses {att['unit']!r}"
        )
    if cap["period"] is None or att["period"] is None:
        blockers.append("missing period on capture or attributed_value")
    elif cap["period"] != att["period"]:
        blockers.append(
            f"period mismatch: capture uses {cap['period']!r}, attributed uses {att['period']!r}"
        )
    if (cap["basis"] is not None or att["basis"] is not None) and cap["basis"] != att["basis"]:
        blockers.append(f"basis mismatch: capture={cap['basis']!r}, attributed={att['basis']!r}")
    if cap["fidelity"] == "F0":
        blockers.append("capture fidelity is F0 (unobserved/unstated)")
    if att["fidelity"] == "F0":
        blockers.append("attributed_value fidelity is F0 (unobserved/unstated)")
    for side, label in ((cap, "capture"), (att, "attributed_value")):
        if side["exclusivity"] not in (None, "exclusive"):
            blockers.append(f"{label} exclusivity not established ({side['exclusivity']!r})")
        elif side["exclusivity_verified"] is not True:
            blockers.append(f"{label} exclusivity not verified (exclusivity_verified is not true)")

    cap_q: Quantity = cap["amount"]
    att_q: Quantity = att["amount"]
    if blockers:
        return {
            "comparable": False,
            "status": "blocked_incomparable",
            "unit": cap["unit"] if cap["unit"] == att["unit"] else None,
            "period": cap["period"] if cap["period"] == att["period"] else None,
            "capture_interval": {"low": round(cap_q.low, 12), "high": round(cap_q.high, 12)},
            "attributed_interval": {"low": round(att_q.low, 12), "high": round(att_q.high, 12)},
            "gap_interval": None,
            "gap_blockers": blockers,
        }

    # Conservative interval: [capture_low - attributed_high, capture_high - attributed_low]
    g_lo = cap_q.low - att_q.high
    g_hi = cap_q.high - att_q.low
    if g_hi < -_EPS:
        status = "under_captured"
    elif g_lo > _EPS:
        status = "over_captured"
    elif abs(g_lo) <= _EPS and abs(g_hi) <= _EPS:
        status = "aligned"
    else:
        status = "indeterminate_interval"

    return {
        "comparable": True,
        "status": status,
        "unit": cap["unit"],
        "period": cap["period"],
        "basis": cap["basis"],
        "capture_interval": {"low": round(cap_q.low, 12), "high": round(cap_q.high, 12)},
        "attributed_interval": {"low": round(att_q.low, 12), "high": round(att_q.high, 12)},
        "gap_interval": {"low": round(g_lo, 12), "high": round(g_hi, 12)},
        "gap_blockers": [],
    }


def _audit_closure(
    consequence_raw: Mapping[str, Any],
    claims_raw: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    check_fields(consequence_raw, _FIELDS["consequence"]["properties"], "consequence")
    if (
        not isinstance(claims_raw, Sequence)
        or isinstance(claims_raw, (str, bytes))
        or not claims_raw
    ):
        raise ValidationError("claims must be a non-empty list")

    w_qty = Quantity.from_raw(consequence_raw.get("amount"), "consequence.amount")
    w_unit = str(consequence_raw.get("unit") or consequence_raw.get("currency") or "").strip()
    if not w_unit:
        raise ValidationError("consequence.unit is required")
    w_metric = str(consequence_raw.get("metric") or "consequence").strip()
    w_period = str(consequence_raw.get("period") or "").strip() or None
    w_fid = _parse_fidelity(consequence_raw.get("fidelity"), "consequence")

    blockers: List[str] = []
    if w_fid == "F0":
        blockers.append("consequence fidelity is F0 (unobserved/unstated)")
    if w_period is None:
        blockers.append("missing period on consequence")

    s_lo = 0.0
    s_hi = 0.0
    claim_rows: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, raw in enumerate(claims_raw):
        check_fields(raw, _FIELDS["claims"]["items"]["properties"], f"claims[{idx}]")
        cid = str(raw.get("id") or f"claim_{idx + 1}").strip()
        if cid in seen_ids:
            raise ValidationError(f"duplicate claim id {cid!r}")
        seen_ids.add(cid)
        c_qty = Quantity.from_raw(raw.get("amount"), f"claims[{idx}].amount")
        if c_qty.low < 0.0:
            raise ValidationError(f"claim {cid!r}: amount.low must be >= 0")
        c_unit = str(raw.get("unit") or raw.get("currency") or w_unit).strip()
        c_period = str(raw.get("period") or "").strip() or None
        c_fid = _parse_fidelity(raw.get("fidelity"), f"claims[{idx}]")
        if c_unit != w_unit:
            blockers.append(
                f"claim {cid!r} unit {c_unit!r} does not match consequence unit {w_unit!r}"
            )
        if c_period is None:
            blockers.append(f"claim {cid!r} has no period")
        elif w_period is not None and c_period != w_period:
            blockers.append(
                f"claim {cid!r} period {c_period!r} does not match consequence period {w_period!r}"
            )
        if c_fid == "F0":
            blockers.append(f"claim {cid!r} fidelity is F0")
        s_lo += c_qty.low
        s_hi += c_qty.high
        claim_rows.append(
            {
                "id": cid,
                "party": str(raw.get("party") or "unassigned"),
                "unit": c_unit,
                "fidelity": c_fid,
                "amount": {"low": round(c_qty.low, 12), "high": round(c_qty.high, 12)},
            }
        )

    if blockers:
        return {
            "comparable": False,
            "status": "blocked_incomparable",
            "metric": w_metric,
            "unit": w_unit,
            "period": w_period,
            "consequence_interval": {"low": round(w_qty.low, 12), "high": round(w_qty.high, 12)},
            "claims_sum_interval": {"low": round(s_lo, 12), "high": round(s_hi, 12)},
            "excess_interval": None,
            "closure_blockers": blockers,
            "claims": claim_rows,
        }

    # Conservative Attribution Closure:
    # - overissued iff S_low > W_high
    # - within_consequence iff S_high <= W_low
    # - possible_overissuance otherwise
    if s_lo > w_qty.high + _EPS:
        status = "overissued"
    elif s_hi <= w_qty.low + _EPS:
        status = "within_consequence"
    else:
        status = "possible_overissuance"

    return {
        "comparable": True,
        "status": status,
        "metric": w_metric,
        "unit": w_unit,
        "period": w_period,
        "consequence_interval": {"low": round(w_qty.low, 12), "high": round(w_qty.high, 12)},
        "claims_sum_interval": {"low": round(s_lo, 12), "high": round(s_hi, 12)},
        "excess_interval": {
            "low": round(s_lo - w_qty.high, 12),
            "high": round(s_hi - w_qty.low, 12),
        },
        "closure_blockers": [],
        "claims": claim_rows,
    }


def audit_capture_gap(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Audit conservative interval Capture Gap and/or Attribution Closure."""
    check_fields(payload, _FIELDS, "audit_capture_gap")

    gap_result: Optional[Dict[str, Any]] = None
    if payload.get("capture") is not None or payload.get("attributed_value") is not None:
        if payload.get("capture") is None or payload.get("attributed_value") is None:
            raise ValidationError(
                "both 'capture' and 'attributed_value' are required for capture gap"
            )
        gap_result = _audit_gap(payload["capture"], payload["attributed_value"])

    closure_result: Optional[Dict[str, Any]] = None
    if payload.get("consequence") is not None or payload.get("claims") is not None:
        if payload.get("consequence") is None or payload.get("claims") is None:
            raise ValidationError(
                "both 'consequence' and 'claims' are required for attribution closure"
            )
        closure_result = _audit_closure(payload["consequence"], payload["claims"])

    if gap_result is None and closure_result is None:
        raise ValidationError(
            "audit_capture_gap requires (capture, attributed_value) and/or (consequence, claims)"
        )

    return {
        "id": str(payload.get("id") or "capture-gap-audit"),
        "title": str(payload.get("title") or "Capture Gap & Attribution Closure Audit"),
        "capture_gap": gap_result,
        "attribution_closure": closure_result,
        "shadow_prices_invented": False,
        "certifies_legal_entitlement": False,
    }
