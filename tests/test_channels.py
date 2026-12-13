"""Observation channel validation and the Data Processing Inequality."""

import math

import pytest

from information_physics.channels import (
    ChannelError,
    ObservationChannel,
    channel_projection,
    relative_entropy,
    relative_entropy_bits,
    shannon_entropy,
)


def binary_channel(flip: float = 0.1) -> ObservationChannel:
    return ObservationChannel(
        id="binary",
        matrix={
            "h0": {"s0": 1.0 - flip, "s1": flip},
            "h1": {"s0": flip, "s1": 1.0 - flip},
        },
    )


def test_rows_must_be_stochastic():
    with pytest.raises(ChannelError):
        ObservationChannel(id="bad", matrix={"h0": {"s0": 0.5, "s1": 0.4}})


def test_negative_probabilities_are_rejected():
    with pytest.raises(ChannelError):
        ObservationChannel(id="bad", matrix={"h0": {"s0": 1.5, "s1": -0.5}})


def test_non_finite_probabilities_are_rejected():
    with pytest.raises(ChannelError):
        ObservationChannel(id="bad", matrix={"h0": {"s0": float("nan"), "s1": 1.0}})


def test_empty_matrix_is_rejected():
    with pytest.raises(ChannelError):
        ObservationChannel(id="bad", matrix={})


def test_negative_cost_is_rejected():
    with pytest.raises(ChannelError):
        ObservationChannel(id="bad", matrix={"h0": {"s0": 1.0}}, cost=-1.0)


def test_relative_entropy_is_zero_for_identical_laws():
    p = {"a": 0.3, "b": 0.7}
    assert relative_entropy(p, dict(p)) == pytest.approx(0.0, abs=1e-12)


def test_relative_entropy_is_infinite_on_disjoint_support():
    assert relative_entropy({"a": 1.0}, {"b": 1.0}) == math.inf


def test_relative_entropy_bits_is_nats_over_ln2():
    p = {"a": 0.8, "b": 0.2}
    q = {"a": 0.5, "b": 0.5}
    assert relative_entropy_bits(p, q) == pytest.approx(relative_entropy(p, q) / math.log(2))


def test_shannon_entropy_of_a_point_mass_is_zero():
    assert shannon_entropy({"a": 1.0}) == pytest.approx(0.0, abs=1e-12)


def test_shannon_entropy_of_uniform_binary_is_one_bit():
    assert shannon_entropy({"a": 0.5, "b": 0.5}) == pytest.approx(math.log(2))


def test_push_forward_produces_a_normalized_signal_law():
    law = binary_channel().push_forward({"h0": 0.5, "h1": 0.5})
    assert math.fsum(law.values()) == pytest.approx(1.0)


def test_push_forward_rejects_unknown_worlds():
    with pytest.raises(ChannelError):
        binary_channel().push_forward({"h9": 1.0})


def test_signal_support_and_possible_worlds():
    channel = binary_channel(flip=0.0)
    assert channel.signal_support(("h0",)) == ("s0",)
    assert channel.possible_worlds(["s1"]) == ("h1",)


def test_data_processing_inequality_holds_for_a_coarse_channel():
    p = {"h0": 0.5, "h1": 0.5}
    q = {"h0": 0.9, "h1": 0.1}
    projection = channel_projection(p, q, binary_channel(flip=0.2))
    assert projection.data_processing_inequality_holds
    assert projection.visible_kl_nats <= projection.full_kl_nats + 1e-9
    assert projection.hidden_residual_nats >= 0.0
    assert 0.0 <= projection.information_retention_ratio <= 1.0


def test_a_channel_that_destroys_everything_has_zero_retention():
    p = {"h0": 0.5, "h1": 0.5}
    q = {"h0": 0.9, "h1": 0.1}
    blind = ObservationChannel(id="blind", matrix={"h0": {"s": 1.0}, "h1": {"s": 1.0}})
    projection = channel_projection(p, q, blind)
    assert projection.visible_kl_nats == pytest.approx(0.0, abs=1e-12)
    assert projection.information_retention_ratio == pytest.approx(0.0)
    assert projection.hidden_residual_nats == pytest.approx(projection.full_kl_nats)


def test_a_perfect_channel_retains_all_information():
    p = {"h0": 0.4, "h1": 0.6}
    q = {"h0": 0.7, "h1": 0.3}
    perfect = ObservationChannel(id="perfect", matrix={"h0": {"h0": 1.0}, "h1": {"h1": 1.0}})
    projection = channel_projection(p, q, perfect)
    assert projection.information_retention_ratio == pytest.approx(1.0)
    assert projection.hidden_residual_nats == pytest.approx(0.0, abs=1e-12)


def test_projection_bits_are_nats_over_ln2():
    projection = channel_projection(
        {"h0": 0.5, "h1": 0.5}, {"h0": 1.0, "h1": 0.0}, binary_channel()
    )
    assert projection.full_kl_bits == pytest.approx(projection.full_kl_nats / math.log(2))


def test_channel_round_trips_through_to_dict():
    channel = binary_channel()
    payload = channel.to_dict()
    assert payload["id"] == "binary"
    assert payload["signals"] == ["s0", "s1"]
    rebuilt = ObservationChannel(id=payload["id"], matrix=payload["matrix"])
    assert rebuilt.matrix == channel.matrix
