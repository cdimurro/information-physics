"""Unrecognized field names are rejected instead of silently dropped."""

from __future__ import annotations

import copy
import json

import pytest

from information_physics import (
    TEMPLATES,
    ValidationError,
    allocate_portfolio,
    audit_capture_gap,
    audit_evidence,
    evaluate_case,
    get_example,
    seal_passport,
    verify_passport,
)
from information_physics.cli import main


def _set(payload, path, value):
    out = copy.deepcopy(payload)
    node = out
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return out


def _case():
    return copy.deepcopy(TEMPLATES["evaluate_case"])


VECTOR = ("actions", 1, "outcomes_by_world", "adverse", 0)

CASE_TYPOS = [
    (("case_guardrails",), {"permit": "breach"}, "'case_guardrails' -> 'case_limits'"),
    (("worlds", 0, "prior"), 0.99, "'prior' -> 'probability'"),
    ((*VECTOR, "guardrails"), {"roof": "breach"}, "'guardrails' -> 'limits'"),
    (("actions", 1, "guardrails_by_world"), {}, "'guardrails_by_world' -> 'limits_by_world'"),
    (("actions", 1, "upfront_cost_currency"), 5, "'upfront_cost_currency' -> 'capital'"),
    (("limit_policy",), {}, "'limit_policy'"),
    (("candidate_channels", 0, "costs"), 1, "'costs'"),
    (("candidate_channels", 0, "cost", "amt"), 1, "'amt'"),
    (("candidate_channels", 0, "observes", "groups"), {}, "'groups'"),
    ((*VECTOR, "capture", "value"), 1, "'value'"),
    ((*VECTOR, "capture", "amount"), {"low": 1, "high": 2, "mid": 1.5}, "'mid'"),
    (("observations",), [{"channel_id": "field_test", "signal": "x", "sig": "y"}], "'sig'"),
    (("limit_verifications",), [{"limit": "p", "status": "pass", "stauts": "x"}], "'stauts'"),
    (("limit_policies",), {"safety_spec": {"max_breach_prob": 0.5}}, "'max_breach_prob'"),
]


@pytest.mark.parametrize("path,value,message", CASE_TYPOS)
def test_evaluate_case_rejects_unrecognized_fields(path, value, message):
    evaluate_case(_case())
    with pytest.raises(ValidationError, match=message):
        evaluate_case(_set(_case(), path, value))


def _parametric_case():
    return {
        "id": "p",
        "continuous_prior": {"distribution": "uniform", "low": 0, "high": 10},
        "actions": [
            {
                "id": "go",
                "capital": 1,
                "parametric_outcomes": {
                    "capture_slope": 10,
                    "limit_rules": [{"name": "load", "max_x": 100}],
                },
            }
        ],
    }


@pytest.mark.parametrize(
    "path,value,message",
    [
        (("actions", 0, "parametric_outcomes", "limit_rules", 0, "maxx"), 3, "'maxx'"),
        (("actions", 0, "parametric_outcomes", "capture_slop"), 3, "'capture_slop'"),
        (("continuous_prior", "std"), 1, "'std'"),
        (("actions", 0, "limits_by_world"), {"q99": {"load": "breach"}}, "unknown worlds"),
    ],
)
def test_parametric_inputs_reject_unrecognized_fields(path, value, message):
    evaluate_case(_parametric_case())
    with pytest.raises(ValidationError, match=message):
        evaluate_case(_set(_parametric_case(), path, value))


@pytest.mark.parametrize(
    "path,value,message",
    [
        (("world_breach_flag",), {}, "'world_breach_flag'"),
        (("world_breach_flags",), {"low_qualty": True}, "unknown worlds"),
        (("claim", "relaton"), "at_most", "'relaton'"),
        (("claim", "value_by_world", "typo"), 1.0, "unknown worlds"),
        (
            ("current_channel", "observes"),
            {
                "mode": "matrix",
                "matrix": {w: {"s": 1} for w in ("low_quality", "high_quality", "x")},
            },
            "unknown worlds",
        ),
    ],
)
def test_audit_evidence_rejects_unrecognized_names(path, value, message):
    base = copy.deepcopy(TEMPLATES["audit_evidence"])
    audit_evidence(base)
    with pytest.raises(ValidationError, match=message):
        audit_evidence(_set(base, path, value))


@pytest.mark.parametrize(
    "path,value,message",
    [
        (("atributed_value",), {}, "'atributed_value'"),
        (("capture", "fidelty"), "F0", "'fidelty'"),
        (("consequence", "metrc"), "x", "'metrc'"),
        (("claims", 0, "fidelty"), "F0", "'fidelty'"),
    ],
)
def test_capture_gap_rejects_unrecognized_fields(path, value, message):
    base = copy.deepcopy(TEMPLATES["audit_capture_gap"])
    audit_capture_gap(base)
    with pytest.raises(ValidationError, match=message):
        audit_capture_gap(_set(base, path, value))


def _portfolio(**extra):
    return {"cases": get_example("fund-portfolio")["payload"]["cases"], **extra}


@pytest.mark.parametrize(
    "extra,message",
    [
        ({"budget": 1}, "'budget'"),
        ({"discount_rate": 0.1}, "discount_rate only applies"),
        ({"periods": [{"id": "y1"}], "budget_currency": 1}, "on each period"),
        ({"periods": [{"id": "y1"}], "max_projects": 1}, "on each period"),
        ({"periods": [{"budget": 1}]}, "'budget'"),
        ({"periods": [{"eligible_case_ids": ["proj-z"]}]}, "match no case"),
    ],
)
def test_portfolio_rejects_fields_it_would_ignore(extra, message):
    with pytest.raises(ValidationError, match=message):
        allocate_portfolio(_portfolio(**extra))


def test_periods_validate_cases_that_no_period_makes_eligible():
    payload = _portfolio(periods=[{"eligible_case_ids": ["proj-a"]}])
    payload["cases"] = copy.deepcopy(payload["cases"])
    payload["cases"][1]["case_guardrails"] = {"permit": "breach"}
    with pytest.raises(ValidationError, match="case_guardrails"):
        allocate_portfolio(payload)


def test_passport_wrappers_reject_unrecognized_fields():
    request = {"kind": "audit_capture_gap", "input": TEMPLATES["audit_capture_gap"]}
    sealed = seal_passport(request)
    with pytest.raises(ValidationError, match="'reslt'"):
        seal_passport({**request, "reslt": {}})
    with pytest.raises(ValidationError, match="'parent_pasport'"):
        verify_passport({"passport": sealed, "parent_pasport": sealed})


def test_ledger_cli_rejects_unrecognized_fields(tmp_path, capsys):
    path = tmp_path / "ledger.json"
    path.write_text(json.dumps({"vectors": [], "guardrails": {}}), encoding="utf-8")
    assert main(["ledger", str(path)]) != 0
    assert "guardrails" in capsys.readouterr().err
