"""Strict v1.1 Case parser enforcing decision_party, period, and baseline invariants."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from ._strict import check_case
from .model import ValidationError, ValueVector, World, normalize_limits
from .model_case import (
    Action,
    Case,
    Channel,
    LimitPolicy,
    LimitVerification,
    Observation,
    parse_channel,
    parse_value_vector,
    parse_world,
)
from .priors import expand_parametric_outcomes, worlds_from_continuous_prior


def resolve_worlds(payload: Mapping[str, Any]) -> Tuple[World, ...]:
    has_worlds = bool(payload.get("worlds"))
    has_prior = payload.get("continuous_prior") is not None
    if has_worlds and has_prior:
        raise ValidationError("supply either 'worlds' or 'continuous_prior', not both")
    if has_prior:
        return worlds_from_continuous_prior(payload["continuous_prior"])
    if not has_worlds:
        raise ValidationError("either 'worlds' or 'continuous_prior' is required")
    return tuple(parse_world(w) for w in payload["worlds"])


def _parse_limit_policies(raw: Optional[Mapping[str, Any]]) -> Dict[str, LimitPolicy]:
    if not raw:
        return {}
    policies: Dict[str, LimitPolicy] = {}
    for name, cfg in raw.items():
        key = str(name).strip()
        if not key:
            raise ValidationError("limit_policies keys must be non-empty")
        if isinstance(cfg, Mapping):
            policies[key] = LimitPolicy(
                max_breach_probability=float(cfg.get("max_breach_probability", 0.0))
            )
        else:
            policies[key] = LimitPolicy(max_breach_probability=float(cfg))
    return dict(sorted(policies.items()))


def _collect_action_parties(raw_actions: Sequence[Mapping[str, Any]]) -> List[str]:
    parties = set()
    for act in raw_actions:
        if act.get("parametric_outcomes"):
            p = act["parametric_outcomes"].get("party")
            if p:
                parties.add(str(p))
        for vecs in (act.get("outcomes_by_world") or {}).values():
            for vec in vecs:
                if vec.get("party"):
                    parties.add(str(vec["party"]))
    return sorted(parties)


def _validate_decision_vectors(
    action_id: str,
    outcomes_by_world: Mapping[str, Tuple[ValueVector, ...]],
    *,
    decision_party: str,
    horizon: str,
    currency: str,
) -> None:
    for wid, vecs in outcomes_by_world.items():
        for vec in vecs:
            if vec.party != decision_party or vec.kind != "change" or vec.capture is None:
                continue
            if vec.capture.currency != currency:
                raise ValidationError(
                    f"action {action_id!r}/{wid!r}: decision_party capture currency "
                    f"{vec.capture.currency!r} does not match case currency {currency!r}"
                )
            if vec.period is not None and vec.period != horizon:
                raise ValidationError(
                    f"action {action_id!r}/{wid!r}: decision_party change period "
                    f"{vec.period!r} does not match case horizon {horizon!r}"
                )


def _check_resolved_limits(
    channels: Sequence[Channel],
    case_limits: Mapping[str, str],
    verifications: Sequence[LimitVerification],
) -> None:
    declared = set(case_limits) | {lv.limit for lv in verifications}
    for channel in channels:
        missing = sorted(set(channel.resolves_case_limits) - declared)
        if missing:
            raise ValidationError(
                f"channel {channel.id!r}: resolves_case_limits {missing} not in 'case_limits'; "
                "declare each one there as 'unverified'"
            )


def _check_limit_worlds(action_id: str, raw: Mapping[str, Any], world_ids: set) -> None:
    unknown = sorted(set(raw) - world_ids)
    if unknown:
        raise ValidationError(
            f"action {action_id!r}: limits_by_world references unknown worlds {unknown}"
        )


def _parse_action(
    raw: Mapping[str, Any],
    worlds: Sequence[World],
    *,
    decision_party: str,
    currency: str,
    horizon: str,
) -> Action:
    aid = str(raw["id"])
    wids = {w.id for w in worlds}
    has_obw = raw.get("outcomes_by_world") is not None
    has_param = raw.get("parametric_outcomes") is not None
    if has_obw and has_param:
        raise ValidationError(
            f"action {aid!r}: supply either 'outcomes_by_world' or 'parametric_outcomes', not both"
        )
    if has_param:
        outcomes, param_limits = expand_parametric_outcomes(
            raw["parametric_outcomes"],
            worlds,
            default_party=decision_party,
            currency=currency,
            horizon=horizon,
        )
        raw_lw = raw.get("limits_by_world") or {}
        _check_limit_worlds(aid, raw_lw, wids)
        merged_lw: Dict[str, Dict[str, str]] = {}
        for wid in wids:
            merged = dict(param_limits.get(wid, {}))
            merged.update(normalize_limits(raw_lw.get(wid)))
            if merged:
                merged_lw[wid] = merged
    else:
        raw_obw = raw.get("outcomes_by_world") or {}
        unknown_w = sorted(set(raw_obw) - wids)
        if unknown_w:
            raise ValidationError(
                f"action {aid!r}: outcomes_by_world references unknown worlds {unknown_w}"
            )
        outcomes = {
            wid: tuple(parse_value_vector(v, currency) for v in raw_obw.get(wid, ()))
            for wid in wids
        }
        raw_lw = raw.get("limits_by_world") or {}
        _check_limit_worlds(aid, raw_lw, wids)
        merged_lw = {wid: normalize_limits(raw_lw[wid]) for wid in raw_lw}

    _validate_decision_vectors(
        aid, outcomes, decision_party=decision_party, horizon=horizon, currency=currency
    )
    action = Action(
        id=aid,
        label=str(raw.get("label") or aid),
        capital=float(raw.get("capital", 0.0)),
        is_baseline=bool(raw.get("is_baseline", False)),
        limits=raw.get("limits") or {},
        limits_by_world=merged_lw,
        outcomes_by_world=outcomes,
    )
    if action.is_baseline:
        has_nonzero = action.capital != 0.0 or any(
            (
                v.capture is not None
                and (v.capture.amount.low != 0.0 or v.capture.amount.high != 0.0)
            )
            or any(r.amount.low != 0.0 or r.amount.high != 0.0 for r in v.real)
            for vecs in action.outcomes_by_world.values()
            for v in vecs
        )
        if has_nonzero:
            raise ValidationError(
                f"baseline action {aid!r} must have zero capital and zero incremental outcomes"
            )
    return action


def parse_case(payload: Mapping[str, Any]) -> Case:
    check_case(payload)
    worlds = resolve_worlds(payload)
    currency = str(payload.get("currency", "USD"))
    horizon = str(payload.get("horizon", "project"))
    raw_actions = list(payload.get("actions") or ())
    if not raw_actions:
        raise ValidationError("case requires at least one action in 'actions'")

    parties = _collect_action_parties(raw_actions)
    raw_dp = payload.get("decision_party")
    if raw_dp is None:
        if len(parties) > 1:
            raise ValidationError(
                f"multiple parties found {parties}; specify 'decision_party' explicitly"
            )
        decision_party = parties[0] if parties else "decision_maker"
    else:
        decision_party = str(raw_dp).strip()
        if not decision_party:
            raise ValidationError("decision_party must be non-empty")

    cur_raw = payload.get("current_channel")
    current_ch = (
        parse_channel(cur_raw, currency)
        if cur_raw is not None
        else Channel(
            id="blind_current",
            label="Unobserved F0 baseline",
            kind="current",
            observes={"mode": "blind"},
        )
    )
    candidates = tuple(
        parse_channel(c, currency) for c in (payload.get("candidate_channels") or ())
    )
    seen_ch = {current_ch.id}
    for ch in candidates:
        if ch.id in seen_ch:
            raise ValidationError(f"duplicate channel id {ch.id!r}")
        seen_ch.add(ch.id)

    actions = tuple(
        _parse_action(
            raw, worlds, decision_party=decision_party, currency=currency, horizon=horizon
        )
        for raw in raw_actions
    )
    if len({a.id for a in actions}) != len(actions):
        raise ValidationError("duplicate action id in case")

    observations = tuple(
        Observation(channel_id=str(o["channel_id"]), signal=str(o["signal"]))
        for o in (payload.get("observations") or ())
    )
    verifications = tuple(
        LimitVerification(
            limit=str(lv["limit"]),
            status=lv["status"],
            evidence=str(lv.get("evidence", "")),
        )
        for lv in (payload.get("limit_verifications") or ())
    )
    case_limits = normalize_limits(payload.get("case_limits"))
    _check_resolved_limits((current_ch, *candidates), case_limits, verifications)
    assumptions = payload.get("assumptions") or []
    if not isinstance(assumptions, list) or not all(isinstance(a, str) for a in assumptions):
        raise ValidationError("assumptions must be a list of strings")
    return Case(
        id=str(payload.get("id") or "case"),
        title=str(payload.get("title") or payload.get("id") or "Information Physics case"),
        currency=currency,
        horizon=horizon,
        decision_party=decision_party,
        worlds=worlds,
        current_channel=current_ch,
        candidate_channels=candidates,
        actions=actions,
        case_limits=case_limits,
        limit_policies=_parse_limit_policies(payload.get("limit_policies")),
        observations=observations,
        limit_verifications=verifications,
        assumptions=tuple(assumptions),
    )
