"""Direct JSON-RPC MCP tests for the zero-dependency stdlib server."""

import io
import json

import pytest

from information_physics._mcp_fallback import (
    MCP_PROTOCOL_VERSION,
    JsonRpcError,
    error_response,
    parse_message,
    serve_stdio,
    success_response,
)
from information_physics.mcp_server import TOOLS, handle_request


def rpc(method, params=None, request_id=1):
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}


def test_initialize_reports_protocol_and_server_info():
    result = handle_request("initialize", {})
    assert result["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert result["serverInfo"]["name"] == "information-physics"
    assert result["serverInfo"]["version"] == "0.1.0"


def test_tools_list_exposes_all_six_tools():
    tools = handle_request("tools/list", {})["tools"]
    assert [tool["name"] for tool in tools] == [
        "evaluate_channel_identification",
        "compute_channel_projection",
        "build_real_value_account",
        "value_of_exergy_information",
        "verify_value_case",
        "list_worked_examples",
    ]
    assert tools == TOOLS


def test_ping_and_notification():
    assert handle_request("ping", {}) == {}
    assert handle_request("notifications/initialized", {}) == {}


def test_empty_resource_and_prompt_lists():
    assert handle_request("resources/list", {}) == {"resources": []}
    assert handle_request("prompts/list", {}) == {"prompts": []}


def test_unknown_method_raises_method_not_found():
    with pytest.raises(JsonRpcError) as exc:
        handle_request("does/not/exist", {})
    assert exc.value.code == -32601


def test_tools_call_identify():
    params = {
        "name": "evaluate_channel_identification",
        "arguments": {
            "claim": "value is high",
            "threshold": 50.0,
            "current_channel_id": "blind",
            "worlds": [
                {"id": "g", "description": "g", "value": 100.0, "probability": 0.5},
                {"id": "b", "description": "b", "value": 10.0, "probability": 0.5},
            ],
            "channels": [{"id": "blind", "matrix": {"g": {"s": 1.0}, "b": {"s": 1.0}}}],
        },
    }
    result = handle_request("tools/call", params)
    assert result["isError"] is False
    payload = json.loads(result["content"][0]["text"])
    assert payload["claim_status"] == "unidentified"


def test_tools_call_projection():
    params = {
        "name": "compute_channel_projection",
        "arguments": {
            "p": {"a": 0.5, "b": 0.5},
            "q": {"a": 1.0, "b": 0.0},
            "channel": {"id": "blind", "matrix": {"a": {"s": 1.0}, "b": {"s": 1.0}}},
        },
    }
    payload = json.loads(handle_request("tools/call", params)["content"][0]["text"])
    assert payload["visible_kl_nats"] == pytest.approx(0.0)
    assert payload["information_retention_ratio"] == pytest.approx(0.0)


def test_tools_call_account():
    params = {
        "name": "build_real_value_account",
        "arguments": {
            "id": "a",
            "label": "A",
            "account_type": "service_flow",
            "affected_party": "society",
            "fidelity_tier": "F2",
            "protected_threshold_met": True,
        },
    }
    payload = json.loads(handle_request("tools/call", params)["content"][0]["text"])
    assert payload["admissible"] is True
    assert payload["dimensions"]["financial_cash_flow"] == 0.0


def test_tools_call_exergy_voi():
    params = {
        "name": "value_of_exergy_information",
        "arguments": {
            "worlds_with_x_dest": [
                {
                    "id": "a",
                    "description": "a",
                    "value": 0.0,
                    "probability": 0.5,
                    "exergy_destroyed_mwh": 100.0,
                },
                {
                    "id": "b",
                    "description": "b",
                    "value": 0.0,
                    "probability": 0.5,
                    "exergy_destroyed_mwh": 20.0,
                },
            ],
            "current_channel": {"id": "blind", "matrix": {"a": {"s": 1.0}, "b": {"s": 1.0}}},
        },
    }
    payload = json.loads(handle_request("tools/call", params)["content"][0]["text"])
    assert payload["expected_exergy_destruction_mwh_ex"] == pytest.approx(60.0)


def test_tools_call_verify_value_case():
    from information_physics.passport import export_value_case

    passport = export_value_case(case_id="c", title="t")
    params = {"name": "verify_value_case", "arguments": {"passport": passport}}
    payload = json.loads(handle_request("tools/call", params)["content"][0]["text"])
    assert payload["valid"] is True


def test_tools_call_list_examples():
    params = {"name": "list_worked_examples", "arguments": {}}
    payload = json.loads(handle_request("tools/call", params)["content"][0]["text"])
    assert len(payload["examples"]) == 4


def test_unknown_tool_raises_invalid_params():
    with pytest.raises(JsonRpcError) as exc:
        handle_request("tools/call", {"name": "nope", "arguments": {}})
    assert exc.value.code == -32602


def test_missing_argument_raises_invalid_params():
    with pytest.raises(JsonRpcError) as exc:
        handle_request("tools/call", {"name": "build_real_value_account", "arguments": {}})
    assert exc.value.code == -32602


def test_bad_argument_value_raises_invalid_params():
    params = {
        "name": "build_real_value_account",
        "arguments": {
            "id": "a",
            "label": "A",
            "account_type": "not-a-type",
            "affected_party": "society",
            "fidelity_tier": "F2",
        },
    }
    with pytest.raises(JsonRpcError) as exc:
        handle_request("tools/call", params)
    assert exc.value.code == -32602


def test_error_and_success_response_shapes():
    assert success_response(1, {"ok": True}) == {"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}
    error = error_response(2, -32601, "nope", {"detail": 1})
    assert error["error"] == {"code": -32601, "message": "nope", "data": {"detail": 1}}


def test_parse_message_rejects_bad_json():
    with pytest.raises(JsonRpcError) as exc:
        parse_message("{not json")
    assert exc.value.code == -32700


def test_parse_message_rejects_wrong_version():
    with pytest.raises(JsonRpcError):
        parse_message(json.dumps({"jsonrpc": "1.0", "method": "ping"}))


def test_parse_message_rejects_non_object():
    with pytest.raises(JsonRpcError):
        parse_message("[1, 2, 3]")


def test_serve_stdio_handles_a_full_session():
    lines = [
        json.dumps(rpc("initialize", {}, 0)),
        json.dumps(rpc("tools/list", {}, 1)),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps(rpc("ping", {}, 2)),
        "not json",
    ]
    out = io.StringIO()
    assert serve_stdio(handle_request, io.StringIO("\n".join(lines) + "\n"), out) == 0
    responses = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [r.get("id") for r in responses] == [0, 1, 2, None]
    assert responses[-1]["error"]["code"] == -32700
    assert all("result" in r for r in responses[:3])


def test_serve_stdio_converts_handler_exceptions_to_internal_errors():
    def boom(method, params):
        raise RuntimeError("kaboom")

    out = io.StringIO()
    serve_stdio(boom, io.StringIO(json.dumps(rpc("x", {}, 7)) + "\n"), out)
    response = json.loads(out.getvalue())
    assert response["id"] == 7
    assert response["error"]["code"] == -32603
    assert "kaboom" in response["error"]["message"]


def test_serve_stdio_never_answers_notifications():
    out = io.StringIO()
    serve_stdio(
        handle_request,
        io.StringIO(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"),
        out,
    )
    assert out.getvalue() == ""
