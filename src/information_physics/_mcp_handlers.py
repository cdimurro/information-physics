"""Handler dispatch map for the 10 curated Information Physics MCP tools."""

from __future__ import annotations

from typing import Any, Callable, Dict, Mapping

from .capture_gap import audit_capture_gap
from .decision import evaluate_case
from .evidence import audit_evidence
from .handoff import render_decision_brief, value_exergy_match
from .measurement import price_measurement, rank_measurements
from .passport import seal_passport, verify_passport
from .portfolio import allocate_portfolio

Handler = Callable[[Mapping[str, Any]], Dict[str, Any]]

HANDLERS: Dict[str, Handler] = {
    "audit_evidence": audit_evidence,
    "evaluate_case": evaluate_case,
    "price_measurement": price_measurement,
    "rank_measurements": rank_measurements,
    "allocate_portfolio": allocate_portfolio,
    "audit_capture_gap": audit_capture_gap,
    "value_exergy_match": value_exergy_match,
    "render_decision_brief": render_decision_brief,
    "seal_passport": seal_passport,
    "verify_passport": verify_passport,
}
