"""Wrong JSON types must be rejected with a validation error, never crash or pass."""

import copy

import pytest

from information_physics import ValidationError, evaluate_case, get_example

BASE = get_example("underwriting")["payload"]


def _with(path, value):
    case = copy.deepcopy(BASE)
    node = case
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return case


@pytest.mark.parametrize(
    "path, value",
    [
        (("case_limits",), 7),
        (("case_limits",), []),
        (("limit_policies",), 7),
        (("actions", 0, "outcomes_by_world"), 7),
        (("actions", 0, "outcomes_by_world", "impaired_collateral"), "zz"),
        (("actions", 0, "limits"), False),
        (("actions", 0, "limits_by_world"), []),
        (("actions", 1, "outcomes_by_world", "impaired_collateral", 0, "limits"), False),
        (("case_limits",), False),
        (("actions", 0, "parametric_outcomes"), ["zz"]),
    ],
)
def test_wrong_type_is_a_validation_error(path, value):
    with pytest.raises(ValidationError):
        evaluate_case(_with(path, value))
