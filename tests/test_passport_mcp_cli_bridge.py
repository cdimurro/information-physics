"""Tests for Passports (v2 + legacy v1), 10-tool MCP server, CLI, Reports, and Exergy Bridge."""

from __future__ import annotations

import io
import json
import math

import pytest

from information_physics import (
    CANONICAL_SINK_C,
    PASSPORT_SCHEMA_V1,
    PASSPORT_SCHEMA_V2,
    PassportError,
    breakeven_exergy_price,
    canonical_sha256,
    entropy_from_exergy,
    evaluate_case,
    exergy_cost_from_currency,
    exergy_measurement_case,
    from_exergy_ledger_record,
    from_exergy_match,
    from_imperative_result,
    get_example,
    render_brief,
    seal_passport,
    verify_passport,
)
from information_physics._mcp_fallback import serve_stdio
from information_physics.cli import main as cli_main
from information_physics.mcp_server import TOOLS, McpSession


def test_v2_passport_self_reproduction_forgery_rejection_and_v1_compat():
    inp = get_example("underwriting")["payload"]
    parent = seal_passport({"kind": "evaluate_case", "input": inp})
    assert parent["schema"] == PASSPORT_SCHEMA_V2
    v = verify_passport({"passport": parent})
    assert v["valid"] is True
    assert v["digest_valid"] is True
    assert v["reproduced"] is True
    assert v["certifies_source_truth"] is False

    # Forged result rejected on seal!
    forged_result = dict(parent["result"], verdict="commit_now")
    with pytest.raises(PassportError, match="does not match"):
        seal_passport({"kind": "evaluate_case", "input": inp, "result": forged_result})

    # Even if result is edited and re-hashed, verify_passport catches reproduced=False!
    tampered = json.loads(json.dumps(parent))
    tampered["result"]["verdict"] = "commit_now"
    body = {k: v for k, v in tampered.items() if k != "digest"}
    tampered["digest"] = canonical_sha256(body)
    v_tamp = verify_passport({"passport": tampered})
    assert v_tamp["digest_valid"] is True
    assert v_tamp["reproduced"] is False
    assert v_tamp["valid"] is False

    # Chained child passport verifies parent chain.
    child = seal_passport(
        {
            "kind": "evaluate_case",
            "input": {
                **inp,
                "observations": [
                    {"channel_id": "independent_engineering_audit", "signal": "audit_clear"}
                ],
            },
            "parent_passport_digest": parent["digest"],
        }
    )
    v_chain = verify_passport({"passport": child, "parent_passport": parent})
    assert v_chain["valid"] is True
    assert v_chain["parent_chain_valid"] is True

    # Legacy v1 read-only verification still works.
    legacy_doc = {
        "schema": PASSPORT_SCHEMA_V1,
        "case_id": "old-1",
        "title": "Legacy",
        "scope_and_nonclaims": [],
    }
    legacy_doc["digest"] = canonical_sha256(legacy_doc)
    v_old = verify_passport(legacy_doc)
    assert v_old["valid"] is True
    assert v_old["legacy_v1"] is True
    assert v_old["reproduced"] is None


@pytest.mark.parametrize("proto", ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"])
def test_mcp_server_protocol_versions_and_10_tools(proto):
    session = McpSession()
    init = session("initialize", {"protocolVersion": proto})
    assert init["protocolVersion"] == proto
    listed = session("tools/list", {})
    assert len(listed["tools"]) == 10
    assert {t["name"] for t in TOOLS} == {
        "audit_evidence",
        "evaluate_case",
        "price_measurement",
        "rank_measurements",
        "allocate_portfolio",
        "audit_capture_gap",
        "value_exergy_match",
        "render_decision_brief",
        "seal_passport",
        "verify_passport",
    }
    structured = proto in {"2025-06-18", "2025-11-25"}
    if structured:
        assert all("outputSchema" in t for t in listed["tools"])
    else:
        assert all("outputSchema" not in t for t in listed["tools"])

    call = session(
        "tools/call", {"name": "evaluate_case", "arguments": get_example("underwriting")["payload"]}
    )
    assert call["isError"] is False
    # Decision record display is appended as second text block.
    assert len(call["content"]) == 2
    assert "UPGRADE CHANNEL FIRST" in call["content"][1]["text"]
    assert ("structuredContent" in call) is structured


def test_mcp_stdio_roundtrip():
    reqs = (
        "\n".join(
            [
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {"protocolVersion": "2025-11-25"},
                    }
                ),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
            ]
        )
        + "\n"
    )
    out = io.StringIO()
    assert serve_stdio(McpSession(), stdin=io.StringIO(reqs), stdout=out) == 0
    lines = [json.loads(line) for line in out.getvalue().strip().splitlines()]
    assert len(lines) == 2
    assert len(lines[1]["result"]["tools"]) == 10


def test_cli_update_passport_chain_and_report(tmp_path):
    uw_file = tmp_path / "uw.json"
    uw_file.write_text(json.dumps(get_example("underwriting")["payload"]), encoding="utf-8")
    p_file = tmp_path / "parent.json"
    c_file = tmp_path / "child.json"
    html_file = tmp_path / "brief.html"

    assert cli_main(["seal", "--kind", "evaluate_case", str(uw_file), "--out", str(p_file)]) == 0
    assert (
        cli_main(
            [
                "update",
                "--passport",
                str(p_file),
                "--observe",
                "independent_engineering_audit:audit_clear",
                "--seal-out",
                str(c_file),
            ]
        )
        == 0
    )
    assert cli_main(["verify", str(c_file), "--parent", str(p_file)]) == 0
    assert cli_main(["report", str(c_file), "--format", "html", "--out", str(html_file)]) == 0
    html = html_file.read_text(encoding="utf-8")
    assert "<!doctype html>" in html
    assert "CANDIDATE COMMITMENT" in html
    assert "<!doctype html>" not in render_brief(
        json.loads(c_file.read_text(encoding="utf-8")), fmt="markdown"
    )
    assert cli_main(["doctor"]) == 0


def test_exergy_bridge_helpers_and_f0_preservation():
    assert CANONICAL_SINK_C == 20.0
    assert math.isclose(entropy_from_exergy(1.0, 20.0), 3600.0 / 293.15)
    assert math.isclose(exergy_cost_from_currency(500.0, 100.0), 5.0)
    assert math.isclose(breakeven_exergy_price(500.0, 10.0) or 0.0, 50.0)

    vec = from_exergy_match(
        {"exergy_destruction_avoided_mwh": 100.0, "protected_threshold_met": True}
    )
    assert vec.real[0].unit == "MWh_ex"
    assert vec.real[1].unit == "MJ/K"

    f0_case = from_exergy_ledger_record(
        {"record_id": "rec-1", "temperature_basis": "not_stated", "thermal_energy_mwh": 12_000.0},
        exergy_price_per_mwh=95.0,
        retrofit_capital=180_000.0,
        sensor_cost=10_000.0,
    )
    assert f0_case["current_channel"]["observes"] == {"mode": "blind"}
    assert evaluate_case(f0_case)["verdict"] == "upgrade_channel"

    imp_case = from_imperative_result(
        {
            "id": "imp-1",
            "capex_currency": 80_000.0,
            "gross_savings_low_currency": 32_000.0,
            "gross_savings_high_currency": 168_000.0,
            "avoided_exergy_low_mwh_ex": 200.0,
            "avoided_exergy_high_mwh_ex": 1400.0,
            "audit_cost_currency": 8_000.0,
            "permit_status": "pass",
        }
    )
    assert evaluate_case(imp_case)["case_id"] == "imp-1"

    m_case = exergy_measurement_case(
        case_id="meas-1",
        avoided_exergy_by_world_mwh_ex={"cold": 100.0, "hot": 2000.0},
        exergy_price_per_mwh=80.0,
        intervention_capital=80_000.0,
        candidate_sensors=[
            {
                "id": "sensor_a",
                "kind": "candidate",
                "cost": {"amount": 4000.0, "currency": "USD"},
                "observes": {"mode": "partition", "groups": {"c": ["cold"], "h": ["hot"]}},
            }
        ],
    )
    assert evaluate_case(m_case)["verdict"] == "upgrade_channel"
