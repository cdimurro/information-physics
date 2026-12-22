"""Reject unrecognized field names so a typo or renamed field never passes silently.

A dropped field such as ``guardrails`` or ``max_x`` would remove a limit without any
sign. Allowed names come from the published input schemas, so the two cannot drift.
"""

from __future__ import annotations

from typing import Any, Collection, Mapping

from ._schemas_primitives import (
    ACTION_SCHEMA,
    CASE_SCHEMA,
    CHANNEL_SCHEMA,
    CONTINUOUS_PRIOR_SCHEMA,
    VALUE_VECTOR_SCHEMA,
    WORLD_SCHEMA,
)
from .model import ValidationError

# Names used by releases before 1.1.0.
_RENAMED = {
    "case_guardrails": "case_limits",
    "checks": "candidate_channels",
    "guardrails": "limits",
    "guardrails_by_world": "limits_by_world",
    "options": "actions",
    "prior": "probability",
    "upfront_cost_currency": "capital",
}
_OBSERVE_FIELDS = {
    "accuracy": ("mode", "value"),
    "blind": ("mode", "signal"),
    "matrix": ("matrix", "mode"),
    "partition": ("groups", "mode"),
}
_PRIOR_COMMON = ("distribution", "fidelity", "id_prefix", "n_quantiles", "unit_label")
_PRIOR_PARAMS = {
    "lognormal": ("mean", "mu", "sigma", "std"),
    "normal": ("mean", "std"),
    "triangular": ("high", "low", "mode"),
    "uniform": ("high", "low"),
}

_CASE = CASE_SCHEMA["properties"]
_CHANNEL = CHANNEL_SCHEMA["properties"]
_COST = _CHANNEL["cost"]["properties"]
_VECTOR = VALUE_VECTOR_SCHEMA["properties"]
_PARAMETRIC = ACTION_SCHEMA["properties"]["parametric_outcomes"]["properties"]


def check_fields(raw: Any, allowed: Collection[str], where: str) -> None:
    """Raise unless ``raw`` is an object whose keys are all in ``allowed``."""
    if not isinstance(raw, Mapping):
        raise ValidationError(f"{where} must be an object")
    unknown = sorted(str(key) for key in raw if key not in allowed)
    if not unknown:
        return
    if "id" in raw:
        where = f"{where} {raw['id']!r}"
    hints = [f"{n!r} -> {_RENAMED[n]!r}" for n in unknown if _RENAMED.get(n) in allowed]
    hint = f" (renamed: {', '.join(hints)})" if hints else ""
    raise ValidationError(
        f"{where}: unrecognized field(s) {unknown}{hint}. Allowed: {sorted(allowed)}"
    )


def _check_rows(rows: Any, allowed: Collection[str], where: str) -> None:
    for idx, row in enumerate(rows or ()):
        check_fields(row, allowed, f"{where}[{idx}]")


def check_optional_object(raw: Any, where: str) -> None:
    if raw is not None and not isinstance(raw, Mapping):
        raise ValidationError(f"{where} must be an object")


def _check_action_shapes(action: Mapping[str, Any], where: str) -> None:
    # Parsers read these with "or {}", which would drop False or [] as "no limits".
    check_optional_object(action.get("limits"), f"{where}.limits")
    limits_by_world = action.get("limits_by_world")
    check_optional_object(limits_by_world, f"{where}.limits_by_world")
    for world_id, limits in (limits_by_world or {}).items():
        check_optional_object(limits, f"{where}.limits_by_world.{world_id}")
    check_optional_object(action.get("parametric_outcomes"), f"{where}.parametric_outcomes")
    by_world = action.get("outcomes_by_world")
    check_optional_object(by_world, f"{where}.outcomes_by_world")
    for world_id, vectors in (by_world or {}).items():
        if not isinstance(vectors, (list, tuple)) or not all(
            isinstance(vector, Mapping) for vector in vectors
        ):
            raise ValidationError(f"{where}.outcomes_by_world.{world_id} must be a list of objects")


def check_case(raw: Any) -> None:
    """Check the case object and its plain rows; nested primitives check themselves."""
    check_fields(raw, _CASE, "case")
    _check_rows(raw.get("actions"), ACTION_SCHEMA["properties"], "actions")
    for idx, action in enumerate(raw.get("actions") or ()):
        _check_action_shapes(action, f"actions[{idx}]")
    check_optional_object(raw.get("case_limits"), "case_limits")
    check_optional_object(raw.get("limit_policies"), "limit_policies")
    _check_rows(
        raw.get("observations"), _CASE["observations"]["items"]["properties"], "observations"
    )
    _check_rows(
        raw.get("limit_verifications"),
        _CASE["limit_verifications"]["items"]["properties"],
        "limit_verifications",
    )
    policy_fields = _CASE["limit_policies"]["additionalProperties"]["properties"]
    for name, policy in (raw.get("limit_policies") or {}).items():
        if isinstance(policy, Mapping):
            check_fields(policy, policy_fields, f"limit_policies.{name}")


def check_world(raw: Any) -> None:
    check_fields(raw, WORLD_SCHEMA["properties"], "world")


def check_channel(raw: Any) -> None:
    check_fields(raw, _CHANNEL, "channel")
    where = f"channel {raw.get('id')!r}"
    cost = raw.get("cost")
    if isinstance(cost, Mapping):
        check_fields(cost, _COST, f"{where} cost")
        _check_rows(
            cost.get("resources"), _COST["resources"]["items"]["properties"], f"{where} resources"
        )
    resolution_fields = _CHANNEL["resolves_case_limits"]["additionalProperties"]["properties"]
    check_optional_object(raw.get("resolves_case_limits"), f"{where} resolves_case_limits")
    for name, spec in (raw.get("resolves_case_limits") or {}).items():
        check_fields(spec, resolution_fields, f"{where} resolves_case_limits.{name}")
    observes = raw.get("observes")
    if isinstance(observes, Mapping):
        mode = str(observes.get("mode", "")).strip()
        allowed = _OBSERVE_FIELDS.get(mode, _CHANNEL["observes"]["properties"])
        check_fields(observes, allowed, f"{where} observes")


def check_value_vector(raw: Any) -> None:
    check_fields(raw, _VECTOR, "value vector")
    check_optional_object(raw.get("limits"), "value vector limits")
    if isinstance(raw.get("capture"), Mapping):
        check_fields(raw["capture"], _VECTOR["capture"]["properties"], "capture")
    _check_rows(raw.get("real"), _VECTOR["real"]["items"]["properties"], "real")


def check_continuous_prior(raw: Mapping[str, Any]) -> None:
    dist = str(raw.get("distribution", "")).strip().lower()
    allowed = (
        _PRIOR_COMMON + _PRIOR_PARAMS[dist]
        if dist in _PRIOR_PARAMS
        else CONTINUOUS_PRIOR_SCHEMA["properties"]
    )
    check_fields(raw, allowed, "continuous_prior")


def check_parametric_outcomes(raw: Any) -> None:
    check_fields(raw, _PARAMETRIC, "parametric_outcomes")
    for key in ("real", "limit_rules"):
        _check_rows(
            raw.get(key), _PARAMETRIC[key]["items"]["properties"], f"parametric_outcomes.{key}"
        )
