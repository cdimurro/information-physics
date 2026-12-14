"""Command line interface, including --json output."""

import json

import pytest

from information_physics.cli import build_parser, main


def write(tmp_path, name, payload):
    path = tmp_path / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


IDENTIFY_PAYLOAD = {
    "claim": "the stream is hot enough",
    "threshold": 0.4,
    "current_channel_id": "blind",
    "worlds": [
        {"id": "hot", "description": "hot", "value": 0.6, "probability": 0.5},
        {"id": "cold", "description": "cold", "value": 0.1, "probability": 0.5},
    ],
    "channels": [
        {"id": "blind", "matrix": {"hot": {"s": 1.0}, "cold": {"s": 1.0}}},
        {"id": "probe", "matrix": {"hot": {"h": 0.9, "s": 0.1}, "cold": {"s": 0.9, "h": 0.1}}},
    ],
}


def test_examples_lists_seven_cases(capsys):
    assert main(["examples"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 7


def test_examples_json_is_canonical_and_complete(capsys):
    assert main(["examples", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 7
    assert {"id", "title", "domain"} <= set(payload[0])


def test_example_by_name_json(capsys):
    assert main(["examples", "wetland_preservation", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["id"] == "wetland_preservation"
    assert "value_case" in payload


def test_identify_json(tmp_path, capsys):
    path = write(tmp_path, "identify.json", IDENTIFY_PAYLOAD)
    assert main(["identify", "--input", path, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["claim_status"] == "unidentified"
    assert len(payload["ranked_measurements"]) == 2


def test_identify_human_output(tmp_path, capsys):
    path = write(tmp_path, "identify.json", IDENTIFY_PAYLOAD)
    assert main(["identify", "--input", path]) == 0
    assert "claim_status = unidentified" in capsys.readouterr().out


def test_account_json(tmp_path, capsys):
    path = write(
        tmp_path,
        "account.json",
        {
            "id": "a",
            "label": "Account",
            "account_type": "asset_state",
            "affected_party": "society",
            "fidelity_tier": "F2",
            "dimensions": {"financial_cash_flow": 3.0},
            "protected_threshold_met": True,
        },
    )
    assert main(["account", "--input", path, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["admissible"] is True


def test_account_breach_is_reported(tmp_path, capsys):
    path = write(
        tmp_path,
        "account.json",
        {
            "id": "a",
            "label": "Account",
            "account_type": "asset_state",
            "affected_party": "society",
            "fidelity_tier": "F2",
            "protected_threshold_met": False,
        },
    )
    assert main(["account", "--input", path]) == 0
    assert "admissible = False" in capsys.readouterr().out


def test_exergy_voi_json(tmp_path, capsys):
    path = write(
        tmp_path,
        "voi.json",
        {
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
            "candidate_channels": [{"id": "perfect", "matrix": {"a": {"a": 1.0}, "b": {"b": 1.0}}}],
        },
    )
    assert main(["exergy-voi", "--input", path, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["expected_exergy_destruction_mwh_ex"] == pytest.approx(60.0)
    assert payload["ranked_channels"][0]["channel_id"] == "perfect"


def test_bridge_match_json(tmp_path, capsys):
    path = write(
        tmp_path,
        "match.json",
        {
            "id": "m",
            "label": "Match",
            "exergy_destroyed_before_mwh": 10.0,
            "exergy_destroyed_after_mwh": 4.0,
            "protected_threshold_met": True,
        },
    )
    assert main(["bridge", "match", "--input", path, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["dimensions"][
        "exergy_destruction_avoided_mwh_ex"
    ] == pytest.approx(6.0)


def test_bridge_ledger_f0_is_unidentified(tmp_path, capsys):
    path = write(tmp_path, "record.json", {"record_id": "R", "temperature_basis": "not_stated"})
    assert main(["bridge", "ledger", "--input", path, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["unidentified"] is True
    assert payload["measurement_recommendation"]["action"] == "measure_source_state"


def test_verify_case_round_trip(tmp_path, capsys):
    assert main(["examples", "wetland_preservation", "--json"]) == 0
    passport = json.loads(capsys.readouterr().out)["value_case"]
    path = write(tmp_path, "passport.json", passport)
    assert main(["verify-case", "--input", path, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["valid"] is True


def test_verify_case_detects_tampering(tmp_path, capsys):
    assert main(["examples", "wetland_preservation", "--json"]) == 0
    passport = json.loads(capsys.readouterr().out)["value_case"]
    passport["title"] = "changed"
    path = write(tmp_path, "passport.json", passport)
    assert main(["verify-case", "--input", path, "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["valid"] is False


def test_parser_requires_a_subcommand():
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_parser_exposes_both_console_scripts():
    text = (__import__("pathlib").Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    assert "information-physics = " in text
    assert "information-physics-mcp = " in text
