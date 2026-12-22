"""A sealed passport still verifies after computed inputs and client JSON round trips."""

from __future__ import annotations

import json
import random

import pytest

from information_physics import (
    evaluate_case,
    get_example,
    list_examples,
    seal_passport,
    verify_passport,
)


def _whole_floats_as_ints(value):
    """Re-serialize like JavaScript's JSON.stringify(JSON.parse(text))."""

    def parse(text):
        number = float(text)
        return int(number) if number.is_integer() else number

    return json.loads(json.dumps(value), parse_float=parse)


def _case(p, payoff=3_000_000.0, capital=1_000_000.0):
    gain = {"party": "o", "capture": {"amount": payoff}}
    return {
        "id": "rt",
        "worlds": [{"id": "a", "probability": p}, {"id": "b", "probability": 1.0 - p}],
        "actions": [
            {"id": "wait", "is_baseline": True, "outcomes_by_world": {}},
            {"id": "go", "capital": capital, "outcomes_by_world": {"a": [gain]}},
        ],
    }


def test_passport_reproduces_from_computed_probabilities():
    rng = random.Random(7)
    for p in [1 / 3, 2 / 7, *(rng.random() for _ in range(40))]:
        sealed = seal_passport({"kind": "evaluate_case", "input": _case(p)})
        checked = verify_passport(sealed)
        assert checked["valid"], (p, checked)


@pytest.mark.parametrize("name", [ex["name"] for ex in list_examples()])
def test_passport_survives_client_round_trips(name):
    spec = get_example(name)
    sealed = seal_passport({"kind": spec["kind"], "input": spec["payload"]})
    for copy_ in (_whole_floats_as_ints(sealed), json.loads(json.dumps(sealed, sort_keys=True))):
        checked = verify_passport(copy_)
        assert checked["digest_valid"] and checked["reproduced"], checked


def test_seal_accepts_a_result_that_went_through_a_client():
    case = _case(1 / 3)
    seal_passport(
        {
            "kind": "evaluate_case",
            "input": _whole_floats_as_ints(case),
            "result": _whole_floats_as_ints(evaluate_case(case)),
        }
    )


def test_editing_a_stored_input_still_breaks_the_digest():
    sealed = seal_passport({"kind": "evaluate_case", "input": _case(1 / 3)})
    sealed["input"]["worlds"][0]["probability"] += 1e-15
    assert verify_passport(sealed)["digest_valid"] is False
