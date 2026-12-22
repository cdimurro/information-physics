"""Handler dispatch map for the 6 curated v1.1 Information Physics MCP tools."""

from __future__ import annotations

from typing import Any, Callable, Dict, Mapping

from .capture_gap import audit_capture_gap
from .decision import evaluate_case
from .evidence import audit_evidence
from .passport import seal_passport, verify_passport
from .portfolio import allocate_portfolio

Handler = Callable[[Mapping[str, Any]], Dict[str, Any]]

HANDLERS: Dict[str, Handler] = {
    "audit_evidence": audit_evidence,
    "evaluate_case": evaluate_case,
    "allocate_portfolio": allocate_portfolio,
    "audit_capture_gap": audit_capture_gap,
    "seal_passport": seal_passport,
    "verify_passport": verify_passport,
}
