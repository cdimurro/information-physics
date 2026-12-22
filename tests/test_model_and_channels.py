"""Tests for v1.1 core primitives, world priors, continuous priors, and channels."""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from information_physics import (
    Channel,
    EvidenceContradictionError,
    Observation,
    Quantity,
    ValidationError,
    World,
    apply_observations,
    compile_channel,
    dpi_projection,
    relative_entropy,
    total_variation,
)
from information_physics._case_parse import parse_case
from information_physics.model_case import normalize_world_prior
from information_physics.priors import expand_parametric_outcomes, worlds_from_continuous_prior


def test_world_prior_all_or_nothing_rule():
    w_all_omitted = (World("a"), World("b"), World("c"))
    p = normalize_world_prior(w_all_omitted)
    assert math.isclose(p["a"], 1 / 3)
    assert math.isclose(sum(p.values()), 1.0)

    w_all_supplied = (World("a", probability=1.0), World("b", probability=3.0))
    p2 = normalize_world_prior(w_all_supplied)
    assert math.isclose(p2["a"], 0.25)
    assert math.isclose(p2["b"], 0.75)

    w_mixed = (World("a", probability=0.4), World("b"))
    with pytest.raises(ValidationError, match="mixed"):
        normalize_world_prior(w_mixed)


def test_channel_compilation_modes_and_partition_validation():
    worlds = (World("w1"), World("w2"), World("w3"))

    blind = compile_channel(Channel("b", observes={"mode": "blind"}), worlds)
    assert all(blind.matrix[w.id] == {"unresolved": 1.0} for w in worlds)

    part = compile_channel(
        Channel("p", observes={"mode": "partition", "groups": {"lo": ["w1"], "hi": ["w2", "w3"]}}),
        worlds,
    )
    assert part.matrix["w1"] == {"lo": 1.0}
    assert part.matrix["w2"] == {"hi": 1.0}
    assert part.matrix["w3"] == {"hi": 1.0}

    with pytest.raises(ValidationError):
        compile_channel(
            Channel(
                "bad_dup",
                observes={"mode": "partition", "groups": {"a": ["w1", "w2"], "b": ["w2", "w3"]}},
            ),
            worlds,
        )
    with pytest.raises(ValidationError):
        compile_channel(
            Channel("bad_miss", observes={"mode": "partition", "groups": {"a": ["w1", "w2"]}}),
            worlds,
        )

    acc = compile_channel(Channel("a", observes={"mode": "accuracy", "value": 0.8}), worlds)
    assert math.isclose(acc.matrix["w1"]["w1"], 0.8)
    assert math.isclose(acc.matrix["w1"]["w2"], 0.1)
    assert math.isclose(sum(acc.matrix["w1"].values()), 1.0)


def test_bayes_observation_exact_rational_and_contradiction_error():
    worlds = (World("bad", probability=0.3), World("good", probability=0.7))
    ch = compile_channel(
        Channel(
            "test",
            observes={
                "mode": "matrix",
                "matrix": {
                    "bad": {"red": 0.9, "green": 0.1},
                    "good": {"red": 0.2, "green": 0.8},
                },
            },
        ),
        worlds,
    )
    prior = normalize_world_prior(worlds)
    post, trace = apply_observations(prior, [Observation("test", "green")], {"test": ch})

    # Exact rational cross-check: P(good|green) = (7/10 * 8/10) / (3/10*1/10 + 7/10*8/10) = 56/59
    exact_good = (
        Fraction(7, 10)
        * Fraction(8, 10)
        / (Fraction(3, 10) * Fraction(1, 10) + Fraction(7, 10) * Fraction(8, 10))
    )
    assert math.isclose(post["good"], float(exact_good), rel_tol=1e-12)
    assert math.isclose(post["bad"], float(1 - exact_good), rel_tol=1e-12)
    assert len(trace) == 1

    # Deterministic partition: impossible signal raises EvidenceContradictionError.
    part = compile_channel(
        Channel(
            "p",
            observes={"mode": "partition", "groups": {"only_bad": ["bad"], "only_good": ["good"]}},
        ),
        worlds,
    )
    with pytest.raises(EvidenceContradictionError):
        apply_observations({"bad": 0.0, "good": 1.0}, [Observation("p", "only_bad")], {"p": part})


def test_dpi_nonnegative_and_total_variation_bounds():
    worlds = (World("a"), World("b"))
    ch = compile_channel(Channel("noisy", observes={"mode": "accuracy", "value": 0.75}), worlds)
    dpi = dpi_projection({"a": 0.9, "b": 0.1}, {"a": 0.3, "b": 0.7}, ch)
    assert 0.0 <= dpi["visible_kl_bits"] <= dpi["full_kl_bits"] + 1e-12
    assert math.isclose(
        dpi["hidden_bits"], dpi["full_kl_bits"] - dpi["visible_kl_bits"], abs_tol=1e-9
    )
    assert 0.0 <= total_variation({"a": 0.9, "b": 0.1}, {"a": 0.3, "b": 0.7}) <= 1.0
    assert relative_entropy({"a": 0.5, "b": 0.5}, {"a": 0.5, "b": 0.5}) == 0.0


def test_continuous_priors_and_parametric_outcomes():
    for spec in (
        {"distribution": "normal", "mean": 100.0, "std": 15.0, "n_quantiles": 5},
        {"distribution": "lognormal", "mu": 4.0, "sigma": 0.3, "n_quantiles": 4},
        {"distribution": "triangular", "low": 10.0, "mode": 20.0, "high": 50.0, "n_quantiles": 5},
        {"distribution": "uniform", "low": 0.0, "high": 10.0, "n_quantiles": 4},
    ):
        worlds = worlds_from_continuous_prior(spec)
        assert len(worlds) == spec["n_quantiles"]
        assert math.isclose(sum(w.probability or 0.0 for w in worlds), 1.0)
        xs = [w.facts["x"] for w in worlds]
        assert xs == sorted(xs)

    worlds = worlds_from_continuous_prior(
        {"distribution": "uniform", "low": 0.0, "high": 10.0, "n_quantiles": 4}
    )
    outcomes, lims = expand_parametric_outcomes(
        {
            "capture_intercept": 10.0,
            "capture_slope": 2.0,
            "limit_rules": [{"name": "min_x", "min_x": 3.0}],
        },
        worlds,
        default_party="op",
        currency="USD",
        horizon="1y",
    )
    assert len(outcomes) == 4
    assert lims["q1"]["min_x"] == "breach"
    assert lims["q4"]["min_x"] == "pass"


def test_parse_case_enforces_multi_party_decision_party_and_baseline_invariants():
    base_case = {
        "id": "c1",
        "currency": "USD",
        "horizon": "1y",
        "worlds": [{"id": "w1", "probability": 1.0}],
        "actions": [
            {
                "id": "a1",
                "capital": 100,
                "outcomes_by_world": {
                    "w1": [
                        {
                            "party": "party_a",
                            "kind": "change",
                            "capture": {"amount": 200, "currency": "USD"},
                        },
                        {
                            "party": "party_b",
                            "kind": "change",
                            "capture": {"amount": 50, "currency": "USD"},
                        },
                    ]
                },
            }
        ],
    }
    with pytest.raises(ValidationError, match="decision_party"):
        parse_case(base_case)

    # Non-zero capital baseline rejected
    bad_base = {
        "id": "c2",
        "decision_party": "p",
        "worlds": [{"id": "w1", "probability": 1.0}],
        "actions": [
            {"id": "b", "is_baseline": True, "capital": 10.0, "outcomes_by_world": {"w1": []}}
        ],
    }
    with pytest.raises(ValidationError, match="baseline"):
        parse_case(bad_base)

    # Mismatched period on decision_party change rejected
    bad_period = {
        "id": "c3",
        "horizon": "1y",
        "decision_party": "p",
        "worlds": [{"id": "w1", "probability": 1.0}],
        "actions": [
            {
                "id": "a",
                "capital": 0.0,
                "outcomes_by_world": {
                    "w1": [
                        {
                            "party": "p",
                            "kind": "change",
                            "period": "5y",
                            "capture": {"amount": 10, "currency": "USD"},
                        }
                    ]
                },
            }
        ],
    }
    with pytest.raises(ValidationError, match="period"):
        parse_case(bad_period)

    assert Quantity.from_raw({"low": 1.0, "high": 5.0}).is_interval is True
    with pytest.raises(ValidationError):
        Quantity(low=5.0, high=1.0)
