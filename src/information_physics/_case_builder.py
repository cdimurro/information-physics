"""Shared construction helpers for the illustrative worked cases.

Private module: not part of the public API surface.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence

from .accounts import RealValueAccount
from .channels import ObservationChannel, channel_projection
from .identification import WorldState, evaluate_channel_identification
from .passport import export_value_case


def channel(
    id: str, cost: float, description: str, rows: Mapping[str, Mapping[str, float]]
) -> ObservationChannel:
    return ObservationChannel(id=id, description=description, cost=cost, matrix=dict(rows))


def perfect(world_ids: Sequence[str], cost: float = 0.0) -> ObservationChannel:
    return channel("perfect_observation", cost, "ideal channel", {w: {w: 1.0} for w in world_ids})


def build_case(
    case_id: str,
    title: str,
    narrative: str,
    worlds: Sequence[WorldState],
    channels: Sequence[ObservationChannel],
    current_channel_id: str,
    claim: str,
    threshold: float,
    accounts: Sequence[RealValueAccount],
    exergy_voi: Optional[Mapping[str, Any]] = None,
    projection_pair: Optional[Sequence[Mapping[str, float]]] = None,
) -> Dict[str, Any]:
    result = evaluate_channel_identification(claim, threshold, worlds, channels, current_channel_id)
    projection = None
    if projection_pair:
        p, q = projection_pair
        projection = channel_projection(
            p, q, next(c for c in channels if c.id == current_channel_id)
        ).to_dict()
    passport = export_value_case(
        case_id=case_id,
        title=title,
        accounts=tuple(account.to_dict() for account in accounts),
        identification=result.to_dict(),
        exergy_value_of_information=dict(exergy_voi) if exergy_voi else None,
        provenance={"kind": "illustrative_worked_example", "empirical": False},
    )
    return {
        "id": case_id,
        "title": title,
        "narrative": narrative,
        "channels": [item.to_dict() for item in channels],
        "accounts": [account.to_dict() for account in accounts],
        "identification": result.to_dict(),
        "channel_projection": projection,
        "exergy_value_of_information": dict(exergy_voi) if exergy_voi else None,
        "value_case": passport,
    }
