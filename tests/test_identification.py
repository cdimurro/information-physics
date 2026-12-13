"""Identified sets, claim status, guardrails and EVPI/EVSI/VoI."""

import math

import pytest

from information_physics.channels import ObservationChannel
from information_physics.identification import (
    ChannelSpec,
    SignalLikelihood,
    WorldState,
    evaluate_channel_identification,
)


def worlds():
    return [
        WorldState("good", "good outcome", 100.0, 0.5, True),
        WorldState("bad", "bad outcome", 10.0, 0.5, True),
    ]


def blind_channel():
    return ObservationChannel(id="blind", matrix={"good": {"s": 1.0}, "bad": {"s": 1.0}})


def blind_for(world_ids):
    return ObservationChannel(id="blind", matrix={w: {"s": 1.0} for w in world_ids})


def perfect_channel(cost=0.0):
    return ObservationChannel(
        id="perfect", cost=cost, matrix={"good": {"g": 1.0}, "bad": {"b": 1.0}}
    )


def test_blind_channel_leaves_the_claim_unidentified():
    result = evaluate_channel_identification(
        "value is high", 50.0, worlds(), [blind_channel()], "blind"
    )
    assert result.claim_status == "unidentified"
    assert result.identified_value_interval == (10.0, 100.0)


def test_perfect_channel_supports_the_claim_on_the_good_signal():
    result = evaluate_channel_identification(
        "value is high", 50.0, worlds(), [perfect_channel()], "perfect"
    )
    statuses = {s.signal_id: s.claim_status for s in result.signal_identifications}
    assert statuses["g"] == "supported"
    assert statuses["b"] == "not_supported"


def test_partially_informative_signal_is_inconclusive():
    three = [
        WorldState("good", "good", 100.0, 1 / 3, True),
        WorldState("mid", "mid", 60.0, 1 / 3, True),
        WorldState("bad", "bad", 10.0, 1 / 3, True),
    ]
    partial = ObservationChannel(
        id="partial",
        matrix={
            "good": {"high": 1.0},
            "mid": {"high": 0.5, "low": 0.5},
            "bad": {"low": 1.0},
        },
    )
    result = evaluate_channel_identification("value is high", 50.0, three, [partial], "partial")
    statuses = {s.signal_id: s.claim_status for s in result.signal_identifications}
    assert statuses["high"] == "supported"
    assert statuses["low"] == "inconclusive"
    assert result.claim_status == "inconclusive"


def test_channel_that_rules_out_nothing_is_unidentified():
    leaky = ObservationChannel(
        id="leaky", matrix={"good": {"g": 0.6, "b": 0.4}, "bad": {"g": 0.4, "b": 0.6}}
    )
    result = evaluate_channel_identification("value is high", 50.0, worlds(), [leaky], "leaky")
    assert result.claim_status == "unidentified"


def test_protected_requirement_breach_blocks_go_even_when_supported():
    guarded = [
        WorldState("good", "good outcome", 100.0, 0.5, True),
        WorldState("bad", "bad outcome", 200.0, 0.5, False),
    ]
    noisy = ObservationChannel(id="noisy", matrix={"good": {"x": 1.0}, "bad": {"x": 1.0}})
    result = evaluate_channel_identification("value is high", 50.0, guarded, [noisy], "noisy")
    assert result.protected_requirement_met is False
    assert result.go_permitted is False


def test_evpi_is_zero_when_no_channel_can_change_the_decision():
    flat = [
        WorldState("a", "a", 10.0, 0.5, True),
        WorldState("b", "b", 10.0, 0.5, True),
    ]
    perfect = ObservationChannel(id="perfect", matrix={"a": {"a": 1.0}, "b": {"b": 1.0}})
    result = evaluate_channel_identification("x", 5.0, flat, [perfect], "perfect")
    assert result.evpi == pytest.approx(0.0, abs=1e-12)


def test_evpi_is_bounded_by_the_maximum_upside():
    result = evaluate_channel_identification(
        "value is high", 50.0, worlds(), [blind_channel(), perfect_channel()], "blind"
    )
    # prior best certain payoff is max(0, 55) = 55; perfect info gives 0.5*100 = 50
    assert result.evpi == pytest.approx(0.0, abs=1e-12)


def test_evpi_for_risky_prior():
    risky = [
        WorldState("win", "win", 100.0, 0.4, True),
        WorldState("lose", "lose", 0.0, 0.6, True),
    ]
    blind = blind_for(["win", "lose"])
    result = evaluate_channel_identification("x", 1.0, risky, [blind], "blind")
    # blind: expected payoff is max(0, 0.4*100) = 40; perfect info yields 0.4*100 = 40
    assert result.prior_expected_value == pytest.approx(40.0)
    assert result.evpi == pytest.approx(0.0, abs=1e-12)


def test_evsi_never_exceeds_evpi():
    for channel in (blind_channel(), perfect_channel()):
        result = evaluate_channel_identification(
            "value is high", 50.0, worlds(), [channel, perfect_channel()], channel.id
        )
        assert result.evsi <= result.evpi + 1e-9


def test_net_value_of_information_subtracts_channel_cost():
    costly = perfect_channel(cost=5.0)
    result = evaluate_channel_identification(
        "value is high", 50.0, worlds(), [blind_channel(), costly], "perfect"
    )
    assert result.net_value_of_information == pytest.approx(result.evsi - 5.0)


def test_ranked_measurements_are_sorted_by_net_value():
    result = evaluate_channel_identification(
        "value is high",
        50.0,
        worlds(),
        [blind_channel(), perfect_channel(), perfect_channel(cost=100.0)],
        "blind",
    )
    nets = [item["net_value_of_information"] for item in result.ranked_measurements]
    assert nets == sorted(nets, reverse=True)


def test_net_gain_over_current_channel_is_reported():
    result = evaluate_channel_identification(
        "value is high", 50.0, worlds(), [blind_channel(), perfect_channel()], "blind"
    )
    assert result.net_gain_over_current_channel >= 0.0


def test_priors_are_normalized():
    unnormalized = [
        WorldState("a", "a", 10.0, 2.0, True),
        WorldState("b", "b", 20.0, 6.0, True),
    ]
    result = evaluate_channel_identification(
        "x", 1.0, unnormalized, [blind_for(["a", "b"])], "blind"
    )
    assert result.prior_expected_value == pytest.approx(17.5)


def test_equal_priors_when_probability_is_omitted():
    worlds_no_prior = [
        WorldState("a", "a", 0.0, None, True),
        WorldState("b", "b", 100.0, None, True),
    ]
    result = evaluate_channel_identification(
        "x", 1.0, worlds_no_prior, [blind_for(["a", "b"])], "blind"
    )
    assert result.prior_expected_value == pytest.approx(50.0)


def test_duplicate_world_ids_are_rejected():
    duplicated = [WorldState("a", "a", 1.0), WorldState("a", "a", 2.0)]
    with pytest.raises(ValueError):
        evaluate_channel_identification("x", 1.0, duplicated, [blind_channel()], "blind")


def test_unknown_current_channel_is_rejected():
    with pytest.raises(ValueError):
        evaluate_channel_identification("x", 1.0, worlds(), [blind_channel()], "missing")


def test_channel_omitting_a_world_is_rejected():
    partial = ObservationChannel(id="partial", matrix={"good": {"g": 1.0}})
    with pytest.raises(ValueError):
        evaluate_channel_identification("x", 1.0, worlds(), [partial], "partial")


def test_negative_probability_is_rejected():
    with pytest.raises(ValueError):
        WorldState("a", "a", 1.0, -0.5)


def test_negative_channel_cost_is_rejected():
    with pytest.raises(ValueError):
        ChannelSpec("c", "candidate", -1.0, ("s",))


def test_signal_likelihood_rejects_negative_likelihoods():
    with pytest.raises(ValueError):
        SignalLikelihood("s", {"a": -0.1})


def test_result_serializes_to_json_safe_dict():
    import json

    result = evaluate_channel_identification(
        "value is high", 50.0, worlds(), [blind_channel(), perfect_channel()], "blind"
    ).to_dict()
    assert json.loads(json.dumps(result))["claim_status"] == "unidentified"
    assert isinstance(result["identified_value_interval"], list)


def test_no_nan_leaks_into_the_result():
    result = evaluate_channel_identification(
        "value is high", 50.0, worlds(), [blind_channel()], "blind"
    )
    for value in (result.evpi, result.evsi, result.net_value_of_information):
        assert math.isfinite(value)
