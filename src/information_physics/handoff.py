"""Tools render_decision_brief and value_exergy_match: move results in and out of a Case."""

from __future__ import annotations

from typing import Any, Dict, Mapping

from ._exergy_math import CANONICAL_SINK_C
from ._schemas_tools import RENDER_DECISION_BRIEF_SCHEMA, VALUE_EXERGY_MATCH_SCHEMA
from ._strict import check_fields
from .exergy_bridge import from_exergy_ledger_record, from_exergy_match
from .model import ValidationError, finite_float
from .passport import PASSPORT_SCHEMA_V2
from .report import render_brief

_BRIEF_KEYS = ("verdict", "funded_commitments", "capture_gap", "attribution_closure")
_RECORD_NUMBERS = ("exergy_price_per_mwh", "retrofit_capital", "sensor_cost")


def render_decision_brief(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Render a tool result or sealed passport as a Markdown or HTML brief."""
    check_fields(payload, RENDER_DECISION_BRIEF_SCHEMA["properties"], "render_decision_brief")
    source = payload.get("payload")
    body = source
    if isinstance(source, Mapping) and source.get("schema") == PASSPORT_SCHEMA_V2:
        body = source.get("result")
    if not isinstance(body, Mapping) or not any(key in body for key in _BRIEF_KEYS):
        raise ValidationError(
            "render_decision_brief: 'payload' must be the output of evaluate_case, "
            "allocate_portfolio or audit_capture_gap, or a passport that seals one"
        )
    fmt = str(payload.get("format") or "markdown")
    content = render_brief(source, fmt=fmt)
    return {"format": "html" if fmt == "html" else "markdown", "content": content}


def value_exergy_match(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Turn an exergy match or an exergy ledger record into evaluate_case input."""
    check_fields(payload, VALUE_EXERGY_MATCH_SCHEMA["properties"], "value_exergy_match")
    match, record = payload.get("match"), payload.get("ledger_record")
    if (match is None) == (record is None):
        raise ValidationError("value_exergy_match: give exactly one of 'match' or 'ledger_record'")
    if match is not None:
        extra = sorted(k for k in payload if k != "match")
        if extra:
            raise ValidationError(f"value_exergy_match: {extra} apply only to 'ledger_record'")
        if not isinstance(match, Mapping):
            raise ValidationError("value_exergy_match: 'match' must be an object")
        return {
            "kind": "value_vector",
            "value_vector": from_exergy_match(match).to_dict(),
            "next_step": "Add value_vector to actions[].outcomes_by_world[world_id] "
            "in an evaluate_case input.",
        }
    if not isinstance(record, Mapping):
        raise ValidationError("value_exergy_match: 'ledger_record' must be an object")
    missing = [k for k in _RECORD_NUMBERS if payload.get(k) is None]
    if missing:
        raise ValidationError(f"value_exergy_match: 'ledger_record' also needs {missing}")
    numbers = {k: finite_float(payload[k], k) for k in _RECORD_NUMBERS}
    negative = sorted(k for k, v in numbers.items() if v < 0.0)
    if negative:
        raise ValidationError(f"value_exergy_match: {negative} must be >= 0")
    case = from_exergy_ledger_record(
        record,
        sink_c=finite_float(payload.get("sink_c", CANONICAL_SINK_C), "sink_c"),
        currency=str(payload.get("currency") or "USD"),
        **numbers,
    )
    return {
        "kind": "case",
        "case": case,
        "next_step": "Review case.assumptions, then pass case to evaluate_case.",
    }
