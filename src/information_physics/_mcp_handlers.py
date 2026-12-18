"""Handler dispatch functions for the Information Physics MCP server (10 curated tools)."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Sequence

from ._complexity_io import evaluate_resource_bounded_identifiability_from_dict
from ._decision_io import (
    allocate_decision_portfolio_from_dict,
    evaluate_decision_policy_response,
)
from ._portfolio import price_measurement_from_dict, rank_measurement_portfolio
from ._sensitivity import compute_measurement_break_even
from .accounts import build_real_value_account
from .channels import ObservationChannel, channel_projection
from .identification import WorldState, evaluate_channel_identification
from .passport import export_value_case, verify_value_case


def _worlds(payload: Sequence[Mapping[str, Any]]) -> List[WorldState]:
    return [
        WorldState(
            id=str(item["id"]),
            description=str(item.get("description", "")),
            value=float(item["value"]),
            probability=item.get("probability"),
            protected_requirement_met=bool(item.get("protected_requirement_met", True)),
            exergy_destroyed_mwh=item.get("exergy_destroyed_mwh"),
        )
        for item in payload
    ]


def _channels(payload: Sequence[Mapping[str, Any]]) -> List[ObservationChannel]:
    return [
        ObservationChannel(
            id=str(item["id"]),
            matrix={str(w): dict(row) for w, row in dict(item["matrix"]).items()},
            description=str(item.get("description", "")),
            cost=float(item.get("cost", 0.0)),
        )
        for item in payload
    ]


def _build_account(params: Mapping[str, Any]) -> Any:
    return build_real_value_account(
        id=str(params["id"]),
        label=str(params["label"]),
        account_type=str(params["account_type"]),
        affected_party=str(params["affected_party"]),
        unit=str(params.get("unit", "MWh_ex")),
        fidelity_tier=str(params["fidelity_tier"]),
        dimensions=params.get("dimensions") or {},
        protected_threshold_met=params.get("protected_threshold_met"),
        notes=params.get("notes") or (),
        currency=params.get("currency"),
        guardrails=params.get("guardrails"),
    )


def _call_evaluate(params: Mapping[str, Any]) -> Dict[str, Any]:
    return evaluate_channel_identification(
        claim=str(params["claim"]),
        threshold=float(params["threshold"]),
        worlds=_worlds(params["worlds"]),
        channels=_channels(params["channels"]),
        current_channel_id=str(params["current_channel_id"]),
        relation=str(params.get("relation", "at_least")),
    ).to_dict()


def _call_projection(params: Mapping[str, Any]) -> Dict[str, Any]:
    channel = _channels([params["channel"]])[0]
    return channel_projection(params["p"], params["q"], channel).to_dict()


def _call_account(params: Mapping[str, Any]) -> Dict[str, Any]:
    return _build_account(params).to_dict()


def _call_price_measurement(params: Mapping[str, Any]) -> Dict[str, Any]:
    res = price_measurement_from_dict(params).to_dict()
    res["break_even_sensitivity"] = compute_measurement_break_even(res)
    return res


def _call_rank_portfolio(params: Mapping[str, Any]) -> Dict[str, Any]:
    cases = [price_measurement_from_dict(item) for item in params["cases"]]
    budget = params.get("budget_currency")
    max_dep = params.get("max_deployments")
    return rank_measurement_portfolio(
        cases,
        budget_currency=None if budget is None else float(budget),
        max_deployments=None if max_dep is None else int(max_dep),
        work_budget_units=int(params.get("work_budget_units", 50_000)),
        optimizer=str(params.get("optimizer", "exact_mckp")),
    )


def _call_rbi(params: Mapping[str, Any]) -> Dict[str, Any]:
    return evaluate_resource_bounded_identifiability_from_dict(params).to_dict()


def _call_policy(params: Mapping[str, Any]) -> Dict[str, Any]:
    return evaluate_decision_policy_response(params)


def _call_allocate(params: Mapping[str, Any]) -> Dict[str, Any]:
    return allocate_decision_portfolio_from_dict(params, include_decision_record=True)


def _call_export_case(params: Mapping[str, Any]) -> Dict[str, Any]:
    return export_value_case(
        case_id=str(params["case_id"]),
        title=str(params["title"]),
        accounts=tuple(params.get("accounts") or ()),
        identification=params.get("identification"),
        exergy_value_of_information=params.get("exergy_value_of_information"),
        provenance=params.get("provenance"),
    )


HANDLERS: Dict[str, Callable[[Mapping[str, Any]], Any]] = {
    "evaluate_decision_policy": _call_policy,
    "allocate_decision_portfolio": _call_allocate,
    "price_measurement": _call_price_measurement,
    "rank_measurement_portfolio": _call_rank_portfolio,
    "evaluate_resource_bounded_identifiability": _call_rbi,
    "evaluate_channel_identification": _call_evaluate,
    "compute_channel_projection": _call_projection,
    "build_real_value_account": _call_account,
    "export_value_case": _call_export_case,
    "verify_value_case": lambda params: verify_value_case(params["passport"]),
}
