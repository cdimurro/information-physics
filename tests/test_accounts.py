"""Vector Real-Value Accounts and non-compensatory guardrails."""

import pytest

from information_physics.accounts import (
    VALUE_DIMENSIONS,
    AccountError,
    account_portfolio_summary,
    build_real_value_account,
)


def account(**overrides):
    params = dict(
        id="a1",
        label="Test account",
        account_type="intervention_change",
        affected_party="society",
        unit="MWh_ex",
        fidelity_tier="F2",
        dimensions={"exergy_destruction_avoided_mwh_ex": 10.0},
        protected_threshold_met=True,
    )
    params.update(overrides)
    return build_real_value_account(**params)


def test_admissible_when_protected_requirement_verified():
    assert account().admissible is True


def test_breached_protected_requirement_is_inadmissible_despite_financial_gain():
    result = account(
        dimensions={"financial_cash_flow": 1_000_000.0, "ecological_integrity": 90.0},
        protected_threshold_met=False,
    )
    assert result.admissible is False
    assert any("cannot compensate" in reason for reason in result.inadmissibility_reasons)


def test_unverified_protected_requirement_is_inadmissible():
    result = account(protected_threshold_met=None)
    assert result.admissible is False
    assert any("unverified" in reason for reason in result.inadmissibility_reasons)


def test_f0_fidelity_is_inadmissible():
    result = account(fidelity_tier="F0")
    assert result.admissible is False
    assert any("F0" in reason for reason in result.inadmissibility_reasons)


def test_negative_protected_dimension_is_inadmissible():
    result = account(dimensions={"human_health_safety": -1.0})
    assert result.admissible is False


def test_unknown_account_type_is_rejected():
    with pytest.raises(AccountError):
        account(account_type="profit")


def test_unknown_fidelity_tier_is_rejected():
    with pytest.raises(AccountError):
        account(fidelity_tier="F9")


def test_unknown_dimension_is_rejected():
    with pytest.raises(AccountError):
        account(dimensions={"market_cap": 1.0})


def test_non_finite_dimension_is_rejected():
    with pytest.raises(AccountError):
        account(dimensions={"financial_cash_flow": float("inf")})


def test_vector_always_reports_every_dimension():
    vector = account().vector
    assert tuple(vector) == VALUE_DIMENSIONS
    assert vector["ecological_integrity"] == 0.0


def test_to_dict_is_json_safe():
    import json

    payload = account().to_dict()
    assert json.loads(json.dumps(payload))["account_type"] == "intervention_change"


def test_portfolio_summary_keeps_parties_separate():
    a = account(id="a", affected_party="society", dimensions={"financial_cash_flow": 5.0})
    b = account(id="b", affected_party="biosphere", dimensions={"ecological_integrity": 7.0})
    summary = account_portfolio_summary([a, b])
    assert summary["account_count"] == 2
    assert set(summary["vectors_by_party"]) == {"society", "biosphere"}
    assert summary["vectors_by_party"]["society"]["financial_cash_flow"] == 5.0
    assert summary["vectors_by_party"]["biosphere"]["financial_cash_flow"] == 0.0


def test_portfolio_summary_counts_inadmissible_accounts():
    ok = account(id="ok")
    bad = account(id="bad", protected_threshold_met=False)
    summary = account_portfolio_summary([ok, bad])
    assert summary["admissible_count"] == 1
    assert summary["inadmissible_count"] == 1
