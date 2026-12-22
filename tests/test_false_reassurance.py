"""Missing information must never read as verified, passed, or measured."""

from __future__ import annotations

import pytest

from information_physics import (
    SCOPE_AND_NONCLAIMS,
    BridgeError,
    PassportError,
    ValidationError,
    allocate_portfolio,
    audit_capture_gap,
    audit_evidence,
    evaluate_case,
    from_exergy_ledger_record,
    from_imperative_result,
    get_schema,
    seal_passport,
    verify_passport,
)
from information_physics.exergy_bridge import from_exergy_match

ECONOMICS = {"exergy_price_per_mwh": 80.0, "retrofit_capital": 250_000.0, "sensor_cost": 12_000.0}
IMPERATIVE = {
    "capex_currency": 80_000.0,
    "gross_savings_low_currency": 90_000.0,
    "gross_savings_high_currency": 168_000.0,
    "avoided_exergy_low_mwh_ex": 200.0,
    "avoided_exergy_high_mwh_ex": 1400.0,
    "audit_cost_currency": 8_000.0,
}


def _vector(limits=None):
    vec = {"party": "p", "kind": "change", "capture": {"amount": 500.0, "currency": "USD"}}
    if limits is not None:
        vec["limits"] = limits
    return vec


def _two_world_case(outcomes, **action_extra):
    return {
        "id": "c",
        "decision_party": "p",
        "worlds": [{"id": "hot"}, {"id": "cold"}],
        "actions": [
            {"id": "wait", "is_baseline": True, "capital": 0.0},
            {"id": "go", "capital": 100.0, "outcomes_by_world": outcomes, **action_extra},
        ],
    }


def test_world_that_omits_a_per_world_limit_blocks_the_action():
    case = _two_world_case({"hot": [_vector({"load": "pass"})], "cold": [_vector()]})
    result = evaluate_case(case)
    assert result["recommended_action_id"] != "go"
    display = result["decision_record"]["display"]
    assert 'Excluded action "go"' in display
    assert "not stated for possible worlds ['cold']" in display


@pytest.mark.parametrize("scope", ["limits", "case_limits"])
def test_declared_action_or_case_pass_covers_silent_worlds(scope):
    case = _two_world_case({"hot": [_vector({"load": "pass"})], "cold": [_vector()]})
    if scope == "limits":
        case["actions"][1]["limits"] = {"load": "pass"}
    else:
        case["case_limits"] = {"load": "pass"}
    assert evaluate_case(case)["verdict"] == "commit_now"


def test_imperative_bridge_requires_figures_and_never_assumes_a_permit():
    with pytest.raises(BridgeError, match="gross_savings_low_currency"):
        from_imperative_result({"id": "x", "capex_currency": 80_000.0})
    result = evaluate_case(from_imperative_result(IMPERATIVE))
    assert result["effective_case_limits"] == {"permit_approved": "unverified"}
    assert result["recommended_action_id"] != "deploy_project"
    display = result["decision_record"]["display"]
    assert "Assumed, not measured:" in display and "45% low, 55% high" in display


def test_ledger_bridge_uses_record_energy_and_keeps_unstated_temperature_blind():
    record = {"record_id": "r", "energy_mwh": 3.0, "fidelity_tier": "F2"}
    case = from_exergy_ledger_record(record, **ECONOMICS)
    assert case["current_channel"]["observes"] == {"mode": "blind"}
    hot = case["actions"][1]["outcomes_by_world"]["hot_600C"][0]
    assert hot["capture"]["amount"] < 3.0 * 80.0
    assert {w["fidelity"] for w in case["worlds"]} == {"F0"}
    display = evaluate_case(case)["decision_record"]["display"]
    assert "Source temperature not stated" in display
    with pytest.raises(BridgeError, match="no energy value"):
        from_exergy_ledger_record({"record_id": "r"}, **ECONOMICS)
    with pytest.raises(TypeError):
        from_exergy_ledger_record(record)


def test_ledger_open_bin_is_screened_at_its_stated_bound():
    record = {"record_id": "r", "energy_mwh": 10.0, "source_c_min": 1000.0}
    case = from_exergy_ledger_record(record, **ECONOMICS)
    assert [w["facts"]["source_c"] for w in case["worlds"]] == [1000.0]


def test_portfolio_record_lists_bridge_assumptions():
    case = from_imperative_result({**IMPERATIVE, "permit_status": "pass"})
    display = allocate_portfolio({"cases": [case]})["decision_record"]["display"]
    assert "assumes: Recovery prior" in display


def test_unstated_match_fidelity_is_f0():
    vec = from_exergy_match({"exergy_destruction_avoided_mwh": 10.0})
    assert {entry.fidelity for entry in vec.real} == {"F0"}


def _side(**extra):
    return {"amount": 100.0, "unit": "USD", "period": "2026", "fidelity": "F2", **extra}


def test_capture_gap_blocks_unstated_exclusivity_and_fidelity():
    unstated = {"amount": 100.0, "unit": "USD", "period": "2026"}
    gap = audit_capture_gap({"capture": unstated, "attributed_value": _side()})["capture_gap"]
    assert gap["comparable"] is False
    blockers = " ".join(gap["gap_blockers"])
    assert "capture fidelity is F0" in blockers
    assert "capture exclusivity not verified" in blockers
    assert "attributed_value exclusivity not verified" in blockers


def test_capture_gap_rejects_string_booleans():
    side = _side(exclusivity_verified="false")
    with pytest.raises(ValidationError, match="must be true or false"):
        audit_capture_gap({"capture": side, "attributed_value": _side()})


@pytest.mark.parametrize("supplied", [[], ["Audited by the supplier."]])
def test_callers_cannot_remove_the_standard_nonclaims(supplied):
    template = get_schema("seal_passport")["template"]
    passport = seal_passport({**template, "scope_and_nonclaims": supplied})
    assert set(SCOPE_AND_NONCLAIMS) | set(supplied) <= set(passport["scope_and_nonclaims"])
    report = verify_passport({"passport": {**passport, "scope_and_nonclaims": []}})
    assert set(SCOPE_AND_NONCLAIMS) <= set(report["scope_and_nonclaims"])
    with pytest.raises(PassportError, match="list of strings"):
        seal_passport({**template, "scope_and_nonclaims": "certified"})


def test_channel_ranking_never_nets_claim_units_against_currency():
    def channel(channel_id, accuracy, cost):
        return {
            "id": channel_id,
            "observes": {"mode": "accuracy", "value": accuracy},
            "cost": {"amount": cost, "currency": "USD"},
        }

    result = audit_evidence(
        {
            "worlds": [{"id": "fail", "probability": 0.4}, {"id": "pass", "probability": 0.6}],
            "current_channel": {"id": "c0", "observes": {"mode": "blind"}},
            "candidate_channels": [
                channel("cheap_weak", 0.75, 1),
                channel("costly_strong", 0.95, 1_000_000),
            ],
            "claim": {
                "value_by_world": {"fail": 0.7, "pass": 1.4},
                "threshold": 1.0,
                "relation": "at_least",
            },
        }
    )
    rows = result["ranked_channel_upgrades"]
    assert [row["channel_id"] for row in rows] == ["costly_strong", "cheap_weak"]
    current = result["claim_audit"]["evsi"]
    for row in rows:
        assert row["evsi_gain_over_current"] == round(row["evsi"] - current, 12)
        assert "net_gain_over_current" not in row


def test_attribution_closure_blocks_unstated_fidelity_and_period():
    closure = audit_capture_gap(
        {
            "consequence": {"amount": 100.0, "unit": "tCO2e", "period": "2026"},
            "claims": [{"id": "a", "amount": 10.0, "fidelity": "F2"}],
        }
    )["attribution_closure"]
    assert closure["status"] == "blocked_incomparable"
    blockers = " ".join(closure["closure_blockers"])
    assert "consequence fidelity is F0" in blockers and "claim 'a' has no period" in blockers
