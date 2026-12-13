"""Zero-dependency JSON-RPC MCP server exposing the kernel as agent tools."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from . import _version
from ._mcp_fallback import (
    INVALID_PARAMS,
    MCP_PROTOCOL_VERSION,
    METHOD_NOT_FOUND,
    JsonRpcError,
    serve_stdio,
)
from .accounts import build_real_value_account
from .channels import ObservationChannel, channel_projection
from .examples import list_worked_examples
from .exergy_voi import value_of_exergy_information
from .identification import WorldState, evaluate_channel_identification
from .passport import verify_value_case

SERVER_NAME = "information-physics"


def _worlds(payload: Sequence[Mapping[str, Any]]) -> List[WorldState]:
    return [
        WorldState(
            id=str(item["id"]),
            description=str(item.get("description", "")),
            value=float(item["value"]),
            probability=item.get("probability"),
            protected_requirement_met=bool(item.get("protected_requirement_met", True)),
            exergy_destroyed_mwh=item.get("exergy_destroyed_mwh"),
        )
        for item in payload
    ]


def _channels(payload: Sequence[Mapping[str, Any]]) -> List[ObservationChannel]:
    return [
        ObservationChannel(
            id=str(item["id"]),
            matrix={str(w): dict(row) for w, row in dict(item["matrix"]).items()},
            description=str(item.get("description", "")),
            cost=float(item.get("cost", 0.0)),
        )
        for item in payload
    ]


def _call_evaluate(params: Mapping[str, Any]) -> Dict[str, Any]:
    result = evaluate_channel_identification(
        claim=str(params["claim"]),
        threshold=float(params["threshold"]),
        worlds=_worlds(params["worlds"]),
        channels=_channels(params["channels"]),
        current_channel_id=str(params["current_channel_id"]),
    )
    return result.to_dict()


def _call_projection(params: Mapping[str, Any]) -> Dict[str, Any]:
    channel = _channels([params["channel"]])[0]
    return channel_projection(params["p"], params["q"], channel).to_dict()


def _call_account(params: Mapping[str, Any]) -> Dict[str, Any]:
    account = build_real_value_account(
        id=str(params["id"]),
        label=str(params["label"]),
        account_type=str(params["account_type"]),
        affected_party=str(params["affected_party"]),
        unit=str(params.get("unit", "MWh_ex")),
        fidelity_tier=str(params["fidelity_tier"]),
        dimensions=params.get("dimensions") or {},
        protected_threshold_met=params.get("protected_threshold_met"),
        notes=params.get("notes") or (),
    )
    return account.to_dict()


def _call_exergy_voi(params: Mapping[str, Any]) -> Dict[str, Any]:
    worlds = _worlds(params["worlds_with_x_dest"])
    current = _channels([params["current_channel"]])[0]
    candidates = _channels(params.get("candidate_channels") or [])
    result = value_of_exergy_information(
        worlds, current, candidates, sink_c=float(params.get("sink_c", 20.0))
    )
    return result.to_dict()


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "evaluate_channel_identification",
        "description": (
            "Identify a claim through a finite observation channel; returns intervals, "
            "status, guardrails, EVPI, EVSI and net VoI."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["claim", "threshold", "worlds", "channels", "current_channel_id"],
            "properties": {
                "claim": {"type": "string"},
                "threshold": {"type": "number"},
                "current_channel_id": {"type": "string"},
                "worlds": {"type": "array", "items": {"type": "object"}},
                "channels": {"type": "array", "items": {"type": "object"}},
            },
        },
    },
    {
        "name": "compute_channel_projection",
        "description": (
            "Project two world distributions through a channel and audit the "
            "Data Processing Inequality."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["p", "q", "channel"],
            "properties": {
                "p": {"type": "object"},
                "q": {"type": "object"},
                "channel": {"type": "object"},
            },
        },
    },
    {
        "name": "build_real_value_account",
        "description": (
            "Build a vector Real-Value Account with non-compensatory protected guardrails."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["id", "label", "account_type", "affected_party", "fidelity_tier"],
            "properties": {
                "id": {"type": "string"},
                "label": {"type": "string"},
                "account_type": {"type": "string"},
                "affected_party": {"type": "string"},
                "fidelity_tier": {"type": "string"},
                "unit": {"type": "string"},
                "dimensions": {"type": "object"},
                "protected_threshold_met": {"type": ["boolean", "null"]},
            },
        },
    },
    {
        "name": "value_of_exergy_information",
        "description": (
            "Thermodynamic value of information: expected MWh_ex and MJ/K avoided by a "
            "better sensor channel."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["worlds_with_x_dest", "current_channel"],
            "properties": {
                "worlds_with_x_dest": {"type": "array", "items": {"type": "object"}},
                "current_channel": {"type": "object"},
                "candidate_channels": {"type": "array", "items": {"type": "object"}},
                "sink_c": {"type": "number"},
            },
        },
    },
    {
        "name": "verify_value_case",
        "description": (
            "Re-derive a Value Case passport digest and report what it does and does not certify."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["passport"],
            "properties": {"passport": {"type": "object"}},
        },
    },
    {
        "name": "list_worked_examples",
        "description": "List the four illustrative worked examples.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

HANDLERS = {
    "evaluate_channel_identification": _call_evaluate,
    "compute_channel_projection": _call_projection,
    "build_real_value_account": _call_account,
    "value_of_exergy_information": _call_exergy_voi,
    "verify_value_case": lambda params: verify_value_case(params["passport"]),
    "list_worked_examples": lambda params: {"examples": list_worked_examples()},
}


def handle_request(method: str, params: Mapping[str, Any]) -> Any:
    """Dispatch one MCP method, raising JSON-RPC errors on bad input."""
    if method == "initialize":
        return {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": _version.__version__},
        }
    if method == "notifications/initialized":
        return {}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        name = str(params.get("name", ""))
        if name not in HANDLERS:
            raise JsonRpcError(INVALID_PARAMS, f"unknown tool {name!r}")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, Mapping):
            raise JsonRpcError(INVALID_PARAMS, "arguments must be an object")
        try:
            payload = HANDLERS[name](arguments)
        except KeyError as exc:
            raise JsonRpcError(INVALID_PARAMS, f"missing argument {exc}") from exc
        except (TypeError, ValueError) as exc:
            raise JsonRpcError(INVALID_PARAMS, str(exc)) from exc
        return {"content": [{"type": "text", "text": _dumps(payload)}], "isError": False}
    if method == "resources/list":
        return {"resources": []}
    if method == "prompts/list":
        return {"prompts": []}
    raise JsonRpcError(METHOD_NOT_FOUND, f"unknown method {method!r}")


def _dumps(payload: Any) -> str:
    import json

    return json.dumps(payload, sort_keys=True, indent=2)


def main() -> int:
    """Entry point for the ``information-physics-mcp`` console script."""
    return serve_stdio(handle_request)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
