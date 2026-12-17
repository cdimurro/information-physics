"""Direct JSON-RPC MCP tests for the zero-dependency stdlib server."""

import io
import json

import pytest

from information_physics import __version__, starter_template
from information_physics._mcp_fallback import (
    MCP_PROTOCOL_VERSION,
    JsonRpcError,
    error_response,
    parse_message,
    serve_stdio,
    success_response,
)
from information_physics.mcp_server import TOOLS, McpSession, handle_request


def rpc(method, params=None, request_id=1):
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}


def test_initialize_reports_protocol_and_server_info():
    result = handle_request("initialize", {})
    assert result["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert result["serverInfo"]["name"] == "information-physics"
    assert result["serverInfo"]["version"] == __version__
    assert "Measurement Economics" in result["instructions"]


def test_tools_list_exposes_ten_curated_tools_with_annotations():
    tools = handle_request("tools/list", {})["tools"]
    assert len(tools) == 10
    assert [tool["name"] for tool in tools] == [
        "evaluate_decision_policy",
        "allocate_decision_portfolio",
        "price_measurement",
        "rank_measurement_portfolio",
        "evaluate_resource_bounded_identifiability",
        "evaluate_channel_identification",
        "compute_channel_projection",
        "build_real_value_account",
        "export_value_case",
        "verify_value_case",
    ]
    assert tools == TOOLS
    for tool in tools:
        assert tool["annotations"] == {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        }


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


def test_tools_call_verify_value_case():
    from information_physics.passport import export_value_case

    passport = export_value_case(case_id="c", title="t")
    params = {"name": "verify_value_case", "arguments": {"passport": passport}}
    payload = json.loads(handle_request("tools/call", params)["content"][0]["text"])
    assert payload["valid"] is True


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


def test_initialize_negotiates_supported_protocol_versions():
    assert handle_request("initialize", {"protocolVersion": "2025-06-18"})["protocolVersion"] == (
        "2025-06-18"
    )
    assert (
        handle_request("initialize", {"protocolVersion": "1999-01-01"})["protocolVersion"]
        == MCP_PROTOCOL_VERSION
    )


@pytest.mark.parametrize("version", ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"])
def test_stdio_negotiates_structured_results_without_changing_text(version):
    lines = [
        rpc("initialize", {"protocolVersion": version}, 0),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        rpc("tools/list", {}, 1),
        rpc(
            "tools/call",
            {"name": "evaluate_decision_policy", "arguments": starter_template("policy")},
            2,
        ),
    ]
    out = io.StringIO()
    source = io.StringIO("".join(json.dumps(line) + "\n" for line in lines))
    assert serve_stdio(McpSession(), source, out) == 0
    initialized, catalog, response = [
        json.loads(line)["result"] for line in out.getvalue().splitlines()
    ]
    assert initialized["protocolVersion"] == version
    tools = catalog["tools"]
    payload = json.loads(response["content"][0]["text"])
    assert payload["verdict"] == "check_first"
    if version in {"2025-06-18", "2025-11-25"}:
        assert all(tool["outputSchema"]["type"] == "object" for tool in tools)
        assert set(tools[0]["outputSchema"]["required"]) <= payload.keys()
        assert response["structuredContent"] == payload
    else:
        assert all("outputSchema" not in tool for tool in tools)
        assert "structuredContent" not in response


def test_passport_tools_expose_nested_input_schemas():
    by_name = {tool["name"]: tool["inputSchema"] for tool in TOOLS}
    export_acct = by_name["export_value_case"]["properties"]["accounts"]["items"]
    assert "id" in export_acct["required"]
    assert "notes" in export_acct["properties"]
    verify_passport = by_name["verify_value_case"]["properties"]["passport"]
    assert verify_passport["required"] == ["schema", "digest"]
    assert "digest" in verify_passport["properties"]


def test_cli_mcp_subcommand_invokes_mcp_server(monkeypatch):
    from information_physics import cli

    called = []
    monkeypatch.setattr(cli, "mcp_main", lambda: called.append(True) or 0)
    assert cli.main(["mcp"]) == 0
    assert called == [True]


def test_server_json_and_readme_mcp_registry_metadata():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "server.json").read_text(encoding="utf-8"))
    assert len(manifest["description"]) <= 100
    assert manifest["version"] == __version__
    pkg = manifest["packages"][0]
    assert pkg["version"] == __version__
    assert pkg["runtimeHint"] == "uvx"
    assert pkg["packageArguments"][0]["value"] == "mcp"
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "<!-- mcp-name: io.github.cdimurro/information-physics -->" in readme
