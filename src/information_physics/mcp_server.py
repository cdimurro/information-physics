"""Zero-dependency JSON-RPC MCP server exposing the 10 curated Information Physics tools."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Mapping

from . import _version
from ._mcp_fallback import (
    INVALID_PARAMS,
    MCP_PROTOCOL_VERSION,
    METHOD_NOT_FOUND,
    JsonRpcError,
    serve_stdio,
)
from ._mcp_handlers import HANDLERS
from ._schemas_outputs import OUTPUT_SCHEMAS
from .model import FIDELITY_TIERS, LIMIT_STATUSES, VECTOR_KINDS
from .schemas import TOOL_SCHEMAS

SERVER_NAME = "information-physics"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
STRUCTURED_VERSIONS = {"2025-06-18", "2025-11-25"}
READ_ONLY_ANNOTATIONS: Dict[str, bool] = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}
SERVER_INSTRUCTIONS = (
    "Information Physics is a zero-dependency engine for Evidence Auditing, "
    "Two-Ledger Real-Value Accounting, Capture-Gap Integrity, and Capital-Commitment Decisions "
    "(and Layer 5 of the Exergy Lab stack). It exposes 10 curated read-only tools: "
    "(1) `audit_evidence` audits channel blindness, DPI bits, claim identification, and "
    "Resource-Bounded Identifiability (B*); "
    "(2) `evaluate_case` runs the unified Bayesian commitment gate (`commit_now`, "
    "`upgrade_channel`, `do_not_commit`, `blocked_by_limit`, `indeterminate_interval`) with "
    "non-compensatory limits, Two-Ledger per-party accounts, follow-up `observations` & "
    "`limit_verifications`, and mandatory `decision_record.display`; "
    "(3) `price_measurement` gives the most one candidate check is worth paying for and "
    "(4) `rank_measurements` ranks several checks by value after cost; "
    "(5) `allocate_portfolio` allocates constrained capital across competing Cases via exact "
    "Branch-and-Bound MCKP (with optional `max_projects`, `expected`/`worst_case_peak`, and "
    "multi-period `periods`) while quarantining limit-blocked cases; "
    "(6) `audit_capture_gap` computes conservative interval Capture Gap with comparability "
    "blockers and Attribution Closure (overissuance audit); "
    "(7) `value_exergy_match` turns an exergy match or ledger record into `evaluate_case` "
    "input and (8) `render_decision_brief` renders a result as Markdown or HTML; "
    "(9) `seal_passport` and (10) `verify_passport` seal and independently re-execute canonical "
    "v2 SHA-256 passports. Always show `decision_record.display` verbatim before any explanation. "
    "Never invent probabilities, prices, or clearances; treat results as screening, not authority."
)


def _tool_spec(name: str, description: str) -> Dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": TOOL_SCHEMAS[name],
        "annotations": dict(READ_ONLY_ANNOTATIONS),
    }


TOOLS: List[Dict[str, Any]] = [
    _tool_spec(
        "audit_evidence",
        "Audit channel blindness (completely_hidden_pairs with TV==0 and "
        "insufficiently_separated_pairs), DPI visible/hidden bits, claim identification under "
        "partial observation, and Resource-Bounded Identifiability (B* compute ladder).",
    ),
    _tool_spec(
        "evaluate_case",
        "PRIMARY DECISION GATE: Evaluate competing actions across uncertain worlds with "
        "non-compensatory limits, optional per-limit breach policies (default 0.0), Two-Ledger "
        "per-party accounts, optional follow-up observations and limit_verifications, and "
        "candidate information channels. Returns commit_now, upgrade_channel (with signal "
        "playbook), do_not_commit, blocked_by_limit, or indeterminate_interval plus verbatim "
        "decision_record.display. Set unresolved approvals to 'unverified' (or null). Screening "
        "only, not clearance.",
    ),
    _tool_spec(
        "price_measurement",
        "PRICE OF ONE CHECK: the most a candidate measurement, inspection or audit is worth "
        "paying for, compared with acting now, and whether its listed cost is worth it. Uses "
        "the same numbers as evaluate_case. Returns a [low, high] price when values are ranges.",
    ),
    _tool_spec(
        "rank_measurements",
        "RANK CHECKS: order every candidate check by value after cost (lowest estimate first), "
        "with the most each is worth paying for. Checks whose results could leave no allowed "
        "action are listed last without a price.",
    ),
    _tool_spec(
        "allocate_portfolio",
        "EXACT CAPITAL ALLOCATOR: Allocate a constrained currency budget (and optional "
        "max_projects or multi-period schedule) across competing Cases via exact Branch-and-Bound "
        "MCKP while quarantining limit-blocked cases. Discounts financial NPV only; never "
        "discounts physical real consequences. Screening only, not clearance.",
    ),
    _tool_spec(
        "audit_capture_gap",
        "Compute conservative interval Capture Gap ([capture_low - attributed_high, "
        "capture_high - attributed_low]) with explicit comparability blockers (unit, period, "
        "basis, F0, unverified exclusivity) and conservative Attribution Closure "
        "(within_consequence, possible_overissuance, or overissued). Unstated fidelity is F0.",
    ),
    _tool_spec(
        "value_exergy_match",
        "EXERGY TO DECISION: turn an exergy match into a Two-Ledger value_vector, or an exergy "
        "ledger record plus exergy price, retrofit capital and sensor cost into a ready "
        "evaluate_case input. A record with no temperature stays unidentified (F0).",
    ),
    _tool_spec(
        "render_decision_brief",
        "BRIEF: render an evaluate_case, allocate_portfolio or audit_capture_gap result (or a "
        "passport that seals one) as a Markdown or HTML decision brief.",
    ),
    _tool_spec(
        "seal_passport",
        "Compute or verify result == compute(kind, input) and seal (kind, input, result, "
        "parent_passport_digest) into a canonical v2 SHA-256 passport. Rejects forged or "
        "mismatched results.",
    ),
    _tool_spec(
        "verify_passport",
        "Verify a v2 (or legacy v1) passport's SHA-256 digest, re-execute input to confirm "
        "reproduced=true/false, verify any supplied parent_passport chain, and report explicit "
        "scope and non-claims.",
    ),
]


def _hint_for(tool_name: str) -> Dict[str, Any]:
    schema = TOOL_SCHEMAS.get(tool_name, {})
    return {
        "required": schema.get("required", []),
        "value_kinds": list(VECTOR_KINDS),
        "fidelity_tiers": list(FIDELITY_TIERS),
        "limit_statuses": list(LIMIT_STATUSES),
    }


def handle_request(method: str, params: Mapping[str, Any], *, structured: bool = False) -> Any:
    """Dispatch one MCP JSON-RPC method with corrective hints on invalid parameters."""
    if method == "initialize":
        requested = str(params.get("protocolVersion") or "")
        version = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else MCP_PROTOCOL_VERSION
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": _version.__version__},
            "instructions": SERVER_INSTRUCTIONS,
        }
    if method in ("notifications/initialized", "ping"):
        return {}
    if method == "tools/list":
        if structured:
            return {
                "tools": [{**tool, "outputSchema": OUTPUT_SCHEMAS[tool["name"]]} for tool in TOOLS]
            }
        return {"tools": TOOLS}
    if method == "tools/call":
        name = str(params.get("name", ""))
        if name not in HANDLERS:
            raise JsonRpcError(
                INVALID_PARAMS,
                f"unknown tool {name!r}; available tools: {sorted(HANDLERS)}",
            )
        arguments = params.get("arguments", {})
        if not isinstance(arguments, Mapping):
            raise JsonRpcError(INVALID_PARAMS, "arguments must be an object")
        try:
            payload = HANDLERS[name](arguments)
        except KeyError as exc:
            raise JsonRpcError(
                INVALID_PARAMS,
                f"missing or unknown key {exc} for {name}",
                data=_hint_for(name),
            ) from exc
        except (TypeError, ValueError) as exc:
            raise JsonRpcError(INVALID_PARAMS, str(exc), data=_hint_for(name)) from exc
        record = payload.get("decision_record")
        encoded = json.dumps(payload, sort_keys=record is None, indent=2, allow_nan=False)
        result: Dict[str, Any] = {"content": [{"type": "text", "text": encoded}], "isError": False}
        if isinstance(record, Mapping) and record.get("display"):
            result["content"].append({"type": "text", "text": str(record["display"])})
        if structured:
            result["structuredContent"] = json.loads(encoded)
        return result
    if method == "resources/list":
        return {"resources": []}
    if method == "prompts/list":
        return {"prompts": []}
    raise JsonRpcError(METHOD_NOT_FOUND, f"unknown method {method!r}")


class McpSession:
    """Keep negotiated result capabilities scoped to one stdio session."""

    def __init__(self) -> None:
        self._structured = False

    def __call__(self, method: str, params: Mapping[str, Any]) -> Any:
        result = handle_request(method, params, structured=self._structured)
        if method == "initialize":
            self._structured = result["protocolVersion"] in STRUCTURED_VERSIONS
        return result


def main() -> int:
    """Entry point for the ``information-physics-mcp`` console script."""
    return serve_stdio(McpSession())


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
