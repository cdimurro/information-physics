"""Zero-dependency JSON-RPC MCP server exposing Information Physics as agent tools."""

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
from ._mcp_outputs import OUTPUT_SCHEMAS
from .accounts import ACCOUNT_TYPES, FIDELITY_TIERS, VALUE_DIMENSIONS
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
    "Information Physics is the real-world Economic and Decision Engine (Layer 5 of Exergy Lab), "
    "built to pair with Layers 2-4 (quantity-and-quality, exergy-ledger, exergy-imperative) or "
    "any external physical/financial simulator. START HERE with the two primary decision tools: "
    "(1) `evaluate_decision_policy` takes competing real-world actions/interventions, uncertain "
    "physical/economic worlds, named non-compensatory guardrails, and optional checks, and returns "
    "ONE clear verdict (`act_now`, `check_first` with an exact signal-by-signal contingency "
    "playbook, `do_not_act`, or `blocked_by_guardrail`); "
    "(2) `allocate_decision_portfolio` allocates a real capital budget and project cap across "
    "multiple competing decisions (mixing `act_now` tiers and `check_first` playbooks) via an "
    "exact Multiple-Choice Knapsack solver while quarantining guardrail-blocked projects. "
    "Show the decision_record.display verbatim before any explanation. Preserve each "
    "independent requirement across follow-ups; passing one or seeing a favorable inspection "
    "cannot clear another. A missing decision record does not support an action recommendation. "
    "Supporting primitives (`price_measurement`, `rank_measurement_portfolio`, "
    "`evaluate_resource_bounded_identifiability`, `evaluate_channel_identification`, "
    "`compute_channel_projection`, `build_real_value_account`, `export_value_case`, "
    "`verify_value_case`) cover Measurement Economics, VoI, DPI, and SHA-256 passports."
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
        "evaluate_decision_policy",
        "PRIMARY DECISION ENGINE: Given competing real-world actions, predicted outcomes across "
        "uncertain worlds (in currency and MWh_ex), named non-compensatory guardrails, and "
        "optional checks, return ACT_NOW, CHECK_FIRST (with exact signal-by-signal action "
        "playbook), DO_NOT_ACT, or BLOCKED_BY_GUARDRAIL before committing capital. "
        "Set unresolved permit or safety approval to null in case_guardrails. "
        "An imperfect inspection is not approval. "
        "Do not invent probabilities, costs, or payoff estimates as facts; report "
        "missing evidence and treat the result as screening, not clearance.",
    ),
    _tool_spec(
        "allocate_decision_portfolio",
        "PRIMARY CAPITAL ALLOCATOR: Allocate a real capital budget and optional max_projects cap "
        "across multiple competing multi-action and check-first decisions via exact MCKP while "
        "quarantining guardrail-blocked projects. Include unresolved approvals in each "
        "project's case_guardrails with null values. Inspection signals do not waive "
        "those requirements. This is screening, not clearance.",
    ),
    _tool_spec(
        "price_measurement",
        "Quantify the cost of physical data blindness (MWh_ex, MJ/K, nats, and real money), "
        "rank candidate sensors/meters/audits by net $ VoI, ROI, payback, and break-even "
        "$/MWh_ex, and emit non-compensatory status-quo vs. measured accounts.",
    ),
    _tool_spec(
        "rank_measurement_portfolio",
        "Solve exact Multiple-Choice Knapsack (MCKP) allocation of an instrumentation/audit "
        "budget across blind physical assets (with Value of Computation and optional "
        "max_deployments cap) while quarantining guardrail-blocked cases.",
    ),
    _tool_spec(
        "evaluate_resource_bounded_identifiability",
        "Audit whether a claim and its protected guardrails are identified within an authorized "
        "integer compute budget (B*), pricing compute cost, real compute MWh_ex, and net VoC.",
    ),
    _tool_spec(
        "evaluate_channel_identification",
        "Evaluate whether current disclosures identify a claim under partial observation; "
        "returns identified value intervals, claim status, guardrail checks, EVPI/EVSI, and "
        "ranked next measurements.",
    ),
    _tool_spec(
        "compute_channel_projection",
        "Project two physical-state distributions through an observation channel and audit the "
        "Data Processing Inequality (visible vs. hidden distinguishability in nats and bits).",
    ),
    _tool_spec(
        "build_real_value_account",
        "Build a per-party non-compensatory Physical-Economic Account with named guardrails, "
        "keeping financial cash flow, physical exergy/entropy, and protected limits separate.",
    ),
    _tool_spec(
        "export_value_case",
        "Mint a canonical, tamper-evident SHA-256 Value Case passport with explicit non-claims.",
    ),
    _tool_spec(
        "verify_value_case",
        "Re-derive a Value Case passport SHA-256 digest and report what it does not certify.",
    ),
]


def _hint_for(tool_name: str) -> Dict[str, Any]:
    schema = TOOL_SCHEMAS.get(tool_name, {})
    return {
        "required": schema.get("required", []),
        "account_types": list(ACCOUNT_TYPES),
        "fidelity_tiers": list(FIDELITY_TIERS),
        "value_dimensions": list(VALUE_DIMENSIONS),
    }


def handle_request(method: str, params: Mapping[str, Any], *, structured: bool = False) -> Any:
    """Dispatch one MCP method, raising JSON-RPC errors with corrective hints on bad input."""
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
        # Keep the legacy JSON text first; clients may decode that block directly.
        encoded = json.dumps(payload, sort_keys=record is None, indent=2, allow_nan=False)
        result = {"content": [{"type": "text", "text": encoded}], "isError": False}
        if record is not None:
            result["content"].append({"type": "text", "text": record["display"]})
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
