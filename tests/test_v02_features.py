"""Tests for v0.2.0 physical-asset pricing, CLI, report, schema, and MCP additions."""

import json

import pytest

from information_physics import (
    WorldState,
    binary_sensor_channel,
    blind_channel,
    build_real_value_account,
    evaluate_channel_identification,
    exergy_cost_from_currency,
    get_schema,
    perfect_channel,
    render_value_case_report,
    run_worked_example,
    starter_template,
    value_of_exergy_information,
)
from information_physics.cli import main
from information_physics.mcp_server import handle_request


def test_channel_builders_produce_valid_stochastic_channels():
    b = blind_channel(["a", "b"])
    p = perfect_channel(["a", "b"], cost=5.0)
    s = binary_sensor_channel("assay", ["a"], ["b"], sensitivity=0.95, specificity=0.90, cost=2.0)
    assert b.possible_worlds(["unresolved"]) == ("a", "b")
    assert p.cost == 5.0
    assert s.matrix["a"]["positive"] == pytest.approx(0.95)
    assert s.matrix["b"]["negative"] == pytest.approx(0.90)


def test_relation_at_most_evaluates_upper_bound_claims():
    worlds = [
        WorldState("low_cost", "under budget", 10.0, 0.5, True),
        WorldState("mid_cost", "on budget", 15.0, 0.5, True),
    ]
    res = evaluate_channel_identification(
        "capex <= 20M",
        20.0,
        worlds,
        [blind_channel(["low_cost", "mid_cost"])],
        "blind",
        relation="at_most",
    )
    assert res.claim_status == "supported"
    assert res.relation == "at_most"
    res_fail = evaluate_channel_identification(
        "capex <= 5M",
        5.0,
        worlds,
        [blind_channel(["low_cost", "mid_cost"])],
        "blind",
        relation="at_most",
    )
    assert res_fail.claim_status == "not_supported"


def test_currency_and_exergy_price_equivalents():
    acc = build_real_value_account(
        id="eq",
        label="Equity",
        account_type="asset_state",
        affected_party="equity_investor",
        unit="USD",
        currency="USD",
        fidelity_tier="F2",
        dimensions={"financial_cash_flow": 500_000.0},
        protected_threshold_met=True,
    )
    assert acc.to_dict()["currency"] == "USD"
    cost_mwh = exergy_cost_from_currency(2500.0, 100.0)
    assert cost_mwh == pytest.approx(25.0)
    worlds = [
        WorldState("h", "hot", 0.0, 0.5, exergy_destroyed_mwh=120.0),
        WorldState("c", "cold", 0.0, 0.5, exergy_destroyed_mwh=40.0),
    ]
    voi = value_of_exergy_information(
        worlds,
        blind_channel(["h", "c"]),
        [perfect_channel(["h", "c"], cost=1.0)],
        exergy_price_per_mwh_ex=100.0,
    ).to_dict()
    assert voi["exergy_price_per_mwh_ex"] == pytest.approx(100.0)
    assert voi["ranked_channels"][0]["net_voi_currency_equivalent"] == pytest.approx(1900.0)


def test_new_asset_and_commodity_worked_examples():
    fac = run_worked_example("facility_acquisition_diligence")
    assert fac["identification"]["ranked_measurements"][0]["channel_id"] == "roof_core_survey"
    assert fac["identification"]["go_permitted"] is False

    comm = run_worked_example("commodity_grade_pricing")
    assert comm["identification"]["ranked_measurements"][0]["channel_id"] == "inline_xrf_assay"


def test_report_renderer_markdown_and_html():
    fac = run_worked_example("facility_acquisition_diligence")
    md = render_value_case_report(fac, "markdown")
    html = render_value_case_report(fac, "html")
    assert "roof_core_survey" in md
    assert "Scope and Non-Claims" in md
    assert "<!doctype html>" in html
    assert "roof_core_survey" in html


def test_cli_new_commands_doctor_schema_project_report(tmp_path, capsys):
    assert main(["doctor", "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["ok"] is True
    assert doc["mcp_tools"] == 10

    assert main(["schema", "identify", "--template"]) == 0
    tmpl = json.loads(capsys.readouterr().out)
    assert "worlds" in tmpl

    assert get_schema("identify")["required"]
    proj_path = tmp_path / "proj.json"
    proj_path.write_text(json.dumps(starter_template("project")), encoding="utf-8")
    assert main(["project", "--input", str(proj_path), "--json"]) == 0
    proj = json.loads(capsys.readouterr().out)
    assert proj["data_processing_inequality_holds"] is True

    case_path = tmp_path / "case.json"
    case_data = run_worked_example("commodity_grade_pricing")
    case_path.write_text(json.dumps(case_data), encoding="utf-8")
    out_html = tmp_path / "memo.html"
    rc = main(["report", "--input", str(case_path), "--format", "html", "--output", str(out_html)])
    assert rc == 0
    assert "inline_xrf_assay" in out_html.read_text(encoding="utf-8")


def test_new_mcp_tools_roundtrip():
    exp_res = json.loads(
        handle_request(
            "tools/call",
            {"name": "export_value_case", "arguments": {"case_id": "c1", "title": "Case 1"}},
        )["content"][0]["text"]
    )
    assert exp_res["digest"]
    ver_res = json.loads(
        handle_request(
            "tools/call", {"name": "verify_value_case", "arguments": {"passport": exp_res}}
        )["content"][0]["text"]
    )
    assert ver_res["valid"] is True
