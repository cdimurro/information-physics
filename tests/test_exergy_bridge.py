"""Exergy Lab interop: F0 honesty, Gouy-Stodola conversion and exergy VoI."""

import math

import pytest

from information_physics.channels import ObservationChannel
from information_physics.exergy_bridge import (
    BridgeError,
    from_exergy_ledger_record,
    from_exergy_match,
)
from information_physics.exergy_voi import (
    ExergyVoIError,
    entropy_from_exergy,
    value_of_exergy_information,
)
from information_physics.identification import WorldState


def test_entropy_from_exergy_matches_gouy_stodola():
    assert entropy_from_exergy(1.0, 20.0) == pytest.approx(3600.0 / 293.15)


def test_entropy_from_exergy_rejects_sub_absolute_zero_sinks():
    with pytest.raises(ExergyVoIError):
        entropy_from_exergy(1.0, -300.0)


def test_from_exergy_match_uses_before_after_destruction():
    account = from_exergy_match(
        {
            "id": "m1",
            "label": "match",
            "exergy_destroyed_before_mwh": 120.0,
            "exergy_destroyed_after_mwh": 40.0,
            "sink_c": 20.0,
            "protected_threshold_met": True,
        }
    )
    assert account.dimension("exergy_destruction_avoided_mwh_ex") == pytest.approx(80.0)
    assert account.dimension("entropy_avoided_mj_per_k") == pytest.approx(80.0 * 3600.0 / 293.15)
    assert account.admissible is True


def test_from_exergy_match_never_reports_negative_avoidance():
    account = from_exergy_match(
        {
            "exergy_destroyed_before_mwh": 10.0,
            "exergy_destroyed_after_mwh": 30.0,
            "protected_threshold_met": True,
        }
    )
    assert account.dimension("exergy_destruction_avoided_mwh_ex") == 0.0


def test_from_exergy_match_requires_a_destruction_field():
    with pytest.raises(BridgeError):
        from_exergy_match({"id": "m1"})


def test_from_exergy_match_rejects_non_finite_sink():
    with pytest.raises(BridgeError):
        from_exergy_match({"exergy_destruction_avoided_mwh": 1.0, "sink_c": float("nan")})


def test_f0_record_maps_to_an_unidentified_channel():
    interop = from_exergy_ledger_record(
        {"record_id": "R-F0", "temperature_basis": "not_stated", "exergy_destroyed_mwh": 50.0}
    )
    assert interop.unidentified is True
    assert interop.fidelity_tier == "F0"
    assert interop.identification.claim_status == "unidentified"
    assert interop.projection.information_retention_ratio == pytest.approx(0.0)
    assert interop.measurement_recommendation["action"] == "measure_source_state"
    assert interop.account.admissible is False


def test_f0_record_never_invents_a_temperature():
    interop = from_exergy_ledger_record({"record_id": "R-F0", "temperature_basis": "not_stated"})
    # one unresolved signal: no reading is fabricated from a missing physical state
    assert interop.channel.signals == ("unresolved",)
    assert all(row == {"unresolved": 1.0} for row in interop.channel.matrix.values())


def test_declared_record_is_identified_and_recommends_nothing():
    interop = from_exergy_ledger_record(
        {"record_id": "R-F2", "source_c": 300.0, "fidelity_tier": "F2"}
    )
    assert interop.unidentified is False
    assert interop.measurement_recommendation["action"] == "none"
    assert "unresolved" in interop.channel.signals


def test_declared_range_narrows_the_bands():
    interop = from_exergy_ledger_record(
        {"record_id": "R-RANGE", "source_c_min": 100.0, "source_c_max": 400.0}
    )
    assert len(interop.identification.identified_world_ids) == 3


def test_exergy_voi_is_zero_for_a_blind_channel_with_certain_outcome():
    worlds = [WorldState("only", "only world", 0.0, 1.0, exergy_destroyed_mwh=10.0)]
    blind = ObservationChannel(id="blind", matrix={"only": {"s": 1.0}})
    result = value_of_exergy_information(worlds, blind)
    assert result.evpi_mwh_ex == pytest.approx(0.0)
    assert result.evsi_mwh_ex == pytest.approx(0.0)
    assert result.expected_exergy_destruction_mwh_ex == pytest.approx(10.0)


def test_exergy_voi_prices_a_perfect_sensor_and_zeroes_uninformative_channels():
    worlds = [
        WorldState("a", "a", 0.0, 0.5, exergy_destroyed_mwh=100.0),
        WorldState("b", "b", 0.0, 0.5, exergy_destroyed_mwh=20.0),
    ]
    blind = ObservationChannel(id="blind", matrix={"a": {"s": 1.0}, "b": {"s": 1.0}})
    noisy_blind = ObservationChannel(
        id="noisy_blind",
        matrix={"a": {"s1": 0.5, "s2": 0.5}, "b": {"s1": 0.5, "s2": 0.5}},
    )
    partial = ObservationChannel(
        id="partial",
        matrix={"a": {"hi": 0.9, "lo": 0.1}, "b": {"hi": 0.1, "lo": 0.9}},
    )
    perfect = ObservationChannel(id="perfect", matrix={"a": {"a": 1.0}, "b": {"b": 1.0}})
    result = value_of_exergy_information(worlds, blind, [noisy_blind, partial, perfect])
    # Baseline = 0.5*100 + 0.5*20 = 60; acting on prior targets 'a' -> prior residual = 10 = EVPI.
    assert result.expected_exergy_destruction_mwh_ex == pytest.approx(60.0)
    assert result.evpi_mwh_ex == pytest.approx(10.0)
    assert result.evsi_mwh_ex == pytest.approx(0.0)
    assert result.evsi_mj_per_k_avoided == pytest.approx(0.0)
    ranked = {item["channel_id"]: item for item in result.ranked_channels}
    assert ranked["noisy_blind"]["evsi_mwh_ex"] == pytest.approx(0.0)
    assert 0.0 < float(ranked["partial"]["evsi_mwh_ex"]) < result.evpi_mwh_ex
    assert ranked["perfect"]["evsi_mwh_ex"] == pytest.approx(10.0)
    assert ranked["perfect"]["evsi_mj_per_k_avoided"] == pytest.approx(10.0 * 3600.0 / 293.15)


def test_exergy_voi_ranks_channels_by_net_value():
    worlds = [
        WorldState("a", "a", 0.0, 0.5, exergy_destroyed_mwh=100.0),
        WorldState("b", "b", 0.0, 0.5, exergy_destroyed_mwh=20.0),
    ]
    blind = ObservationChannel(id="blind", matrix={"a": {"s": 1.0}, "b": {"s": 1.0}})
    costly = ObservationChannel(
        id="perfect", cost=1000.0, matrix={"a": {"a": 1.0}, "b": {"b": 1.0}}
    )
    result = value_of_exergy_information(worlds, blind, [costly])
    assert result.ranked_channels[0]["channel_id"] == "blind"
    assert result.net_value_of_information_mwh_ex == pytest.approx(result.evsi_mwh_ex)


def test_exergy_voi_requires_destruction_values():
    world = WorldState("a", "a", 0.0, 1.0)
    with pytest.raises(ExergyVoIError):
        value_of_exergy_information([world], ObservationChannel(id="c", matrix={"a": {"s": 1.0}}))


def test_exergy_voi_requires_at_least_one_world():
    with pytest.raises(ExergyVoIError):
        value_of_exergy_information([], ObservationChannel(id="c", matrix={"a": {"s": 1.0}}))


def test_exergy_voi_values_are_finite():
    worlds = [
        WorldState("a", "a", 0.0, 0.5, exergy_destroyed_mwh=100.0),
        WorldState("b", "b", 0.0, 0.5, exergy_destroyed_mwh=20.0),
    ]
    blind = ObservationChannel(id="blind", matrix={"a": {"s": 1.0}, "b": {"s": 1.0}})
    result = value_of_exergy_information(worlds, blind)
    for value in (result.evsi_mwh_ex, result.evsi_mj_per_k_avoided, result.evpi_mwh_ex):
        assert math.isfinite(value)
