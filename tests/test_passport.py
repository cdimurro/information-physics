"""Value Case passport export, digest stability and tamper detection."""

import pytest

from information_physics import __version__
from information_physics.canonical import canonical_sha256
from information_physics.examples import run_worked_example
from information_physics.passport import (
    SCOPE_AND_NONCLAIMS,
    PassportError,
    export_value_case,
    verify_value_case,
)


def simple_case(**kwargs):
    params = dict(
        case_id="case-1",
        title="A test case",
        accounts=({"id": "a", "dimensions": {"financial_cash_flow": 1.0}},),
        provenance={"kind": "test"},
    )
    params.update(kwargs)
    return export_value_case(**params)


def test_export_carries_schema_version_and_digest():
    passport = simple_case()
    assert passport["schema"] == "information-physics/value-case/v1"
    assert passport["generator_version"] == __version__
    assert len(passport["digest"]) == 64


def test_export_is_deterministic():
    assert canonical_sha256(simple_case()) == canonical_sha256(simple_case())


def test_verify_accepts_a_fresh_passport():
    result = verify_value_case(simple_case())
    assert result["valid"] is True
    assert result["claimed_digest"] == result["recomputed_digest"]


def test_verify_detects_tampering():
    passport = simple_case()
    passport["title"] = "Tampered"
    assert verify_value_case(passport)["valid"] is False


def test_verify_detects_a_removed_field():
    passport = simple_case()
    del passport["provenance"]
    assert verify_value_case(passport)["valid"] is False


def test_verify_never_claims_to_certify_source_truth_or_spending():
    result = verify_value_case(simple_case())
    assert result["certifies_source_truth"] is False
    assert result["authorizes_spending"] is False


def test_scope_and_nonclaims_are_explicit():
    passport = simple_case()
    assert passport["scope_and_nonclaims"] == list(SCOPE_AND_NONCLAIMS)
    assert any("not certify source truth" in line for line in SCOPE_AND_NONCLAIMS)
    assert any("not an authorization to spend" in line for line in SCOPE_AND_NONCLAIMS)


def test_missing_case_id_is_rejected():
    with pytest.raises(PassportError):
        export_value_case(case_id="", title="x")


def test_verify_rejects_unknown_schema():
    passport = simple_case()
    passport["schema"] = "something/else/v9"
    with pytest.raises(PassportError):
        verify_value_case(passport)


def test_verify_rejects_missing_digest():
    passport = simple_case()
    del passport["digest"]
    with pytest.raises(PassportError):
        verify_value_case(passport)


def test_verify_rejects_non_mapping():
    with pytest.raises(PassportError):
        verify_value_case(["not", "a", "passport"])  # type: ignore[arg-type]


def test_worked_example_passport_verifies():
    for name in ("wetland_preservation", "copper_circularity", "open_science_option"):
        assert verify_value_case(run_worked_example(name)["value_case"])["valid"] is True


def test_worked_example_passport_marks_provenance_as_non_empirical():
    passport = run_worked_example("wetland_preservation")["value_case"]
    assert passport["provenance"]["empirical"] is False
