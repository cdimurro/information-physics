"""Thermodynamic Value of Information.

A sensor is worth what the exergy destruction it prevents is worth. This module
prices observation channels in ``MWh_ex`` (and the equivalent avoided entropy
generation in ``MJ/K``), with optional non-blended currency equivalents when an
explicit ``exergy_price_per_mwh_ex`` is supplied.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from .channels import ObservationChannel
from .identification import WorldState

SINK_K_OFFSET = 273.15
MJ_PER_MWH = 3600.0


class ExergyVoIError(ValueError):
    """Raised when exergy Value-of-Information inputs are physically undefined."""


__all__ = [
    "SINK_K_OFFSET",
    "MJ_PER_MWH",
    "ExergyVoIError",
    "ExergyValueOfInformation",
    "entropy_from_exergy",
    "exergy_cost_from_currency",
    "value_of_exergy_information",
]


def entropy_from_exergy(exergy_mwh: float, sink_c: float) -> float:
    """Gouy-Stodola: ``S_gen = X_dest / T0`` with ``1 MWh = 3600 MJ``."""
    sink_k = sink_c + SINK_K_OFFSET
    if sink_k <= 0.0:
        raise ExergyVoIError("sink temperature must be above absolute zero")
    return exergy_mwh * MJ_PER_MWH / sink_k


def exergy_cost_from_currency(cost_currency: float, price_per_mwh_ex: float) -> float:
    """Convert a monetary sensor/audit cost into its ``MWh_ex`` equivalent."""
    if not math.isfinite(cost_currency) or cost_currency < 0.0:
        raise ExergyVoIError(
            f"cost_currency must be finite and non-negative, got {cost_currency!r}"
        )
    if not math.isfinite(price_per_mwh_ex) or price_per_mwh_ex <= 0.0:
        raise ExergyVoIError(
            f"price_per_mwh_ex must be finite and positive, got {price_per_mwh_ex!r}"
        )
    return cost_currency / price_per_mwh_ex


@dataclass(frozen=True)
class ExergyValueOfInformation:
    """Value of a better sensor expressed in avoided exergy destruction."""

    current_channel_id: str
    sink_c: float
    expected_exergy_destruction_mwh_ex: float
    evpi_mwh_ex: float
    evsi_mwh_ex: float
    net_value_of_information_mwh_ex: float
    evsi_mj_per_k_avoided: float
    ranked_channels: Tuple[Dict[str, object], ...]
    exergy_price_per_mwh_ex: Optional[float] = None

    def to_dict(self) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "current_channel_id": self.current_channel_id,
            "sink_c": self.sink_c,
            "expected_exergy_destruction_mwh_ex": self.expected_exergy_destruction_mwh_ex,
            "evpi_mwh_ex": self.evpi_mwh_ex,
            "evsi_mwh_ex": self.evsi_mwh_ex,
            "net_value_of_information_mwh_ex": self.net_value_of_information_mwh_ex,
            "evsi_mj_per_k_avoided": self.evsi_mj_per_k_avoided,
            "ranked_channels": [dict(item) for item in self.ranked_channels],
        }
        if self.exergy_price_per_mwh_ex is not None:
            payload["exergy_price_per_mwh_ex"] = self.exergy_price_per_mwh_ex
        return payload


def _posterior(
    channel: ObservationChannel, prior: Mapping[str, float]
) -> Dict[str, Dict[str, float]]:
    law = channel.push_forward(prior)
    out: Dict[str, Dict[str, float]] = {}
    for signal, probability in law.items():
        if probability <= 0.0:
            continue
        support = channel.possible_worlds([signal])
        raw = {wid: prior[wid] * channel.matrix[wid][signal] for wid in support}
        mass = math.fsum(raw.values())
        if mass > 0.0:
            out[signal] = {wid: value / mass for wid, value in raw.items()}
    return out


def value_of_exergy_information(
    worlds_with_x_dest: Sequence[WorldState],
    current_channel: ObservationChannel,
    candidate_channels: Sequence[ObservationChannel] = (),
    *,
    sink_c: float = 20.0,
    exergy_price_per_mwh_ex: Optional[float] = None,
) -> ExergyValueOfInformation:
    """Expected ``MWh_ex`` and ``MJ/K`` avoided by deploying a better channel.

    The decision is which destruction mechanism to address: addressing a world
    removes that world's exergy destruction, so residual destruction is
    ``total - max_w p(w) * x_w``. Channel ``cost`` is denominated in ``MWh_ex``.
    """
    if not worlds_with_x_dest:
        raise ExergyVoIError("at least one world is required")
    if exergy_price_per_mwh_ex is not None and (
        not math.isfinite(exergy_price_per_mwh_ex) or exergy_price_per_mwh_ex < 0.0
    ):
        raise ExergyVoIError("exergy_price_per_mwh_ex must be finite and non-negative")
    losses: Dict[str, float] = {}
    for world in worlds_with_x_dest:
        if world.exergy_destroyed_mwh is None:
            raise ExergyVoIError(f"world {world.id!r} is missing exergy_destroyed_mwh")
        losses[world.id] = max(0.0, float(world.exergy_destroyed_mwh))
    raw_prior = {
        w.id: (1.0 if w.probability is None else float(w.probability)) for w in worlds_with_x_dest
    }
    total = math.fsum(raw_prior.values())
    prior = {wid: mass / total for wid, mass in raw_prior.items()}
    baseline = math.fsum(prior[wid] * losses[wid] for wid in prior)
    prior_residual = baseline - max(prior[wid] * losses[wid] for wid in prior)

    def residual(channel: ObservationChannel) -> float:
        law = channel.push_forward(prior)
        posteriors = _posterior(channel, prior)
        expected = 0.0
        for signal, posterior in posteriors.items():
            # One mechanism is addressed per signal; weight each conditional
            # residual by P(signal) so E_y[residual(y)] obeys Blackwell bounds.
            cond_residual = math.fsum(p * losses[wid] for wid, p in posterior.items()) - max(
                p * losses[wid] for wid, p in posterior.items()
            )
            expected += law[signal] * cond_residual
        return expected

    evpi = max(0.0, prior_residual)
    evsi = max(0.0, prior_residual - residual(current_channel))
    ranked: List[Dict[str, object]] = []
    for channel in [current_channel, *candidate_channels]:
        gain = max(0.0, prior_residual - residual(channel))
        net = gain - channel.cost
        entry: Dict[str, object] = {
            "channel_id": channel.id,
            "description": channel.description,
            "evsi_mwh_ex": gain,
            "cost_mwh_ex": channel.cost,
            "net_value_of_information_mwh_ex": net,
            "evsi_mj_per_k_avoided": entropy_from_exergy(gain, sink_c),
        }
        if exergy_price_per_mwh_ex is not None:
            entry["evsi_currency_equivalent"] = gain * exergy_price_per_mwh_ex
            entry["net_voi_currency_equivalent"] = net * exergy_price_per_mwh_ex
        ranked.append(entry)
    ranked.sort(
        key=lambda item: (-float(item["net_value_of_information_mwh_ex"]), str(item["channel_id"]))
    )
    return ExergyValueOfInformation(
        current_channel_id=current_channel.id,
        sink_c=sink_c,
        expected_exergy_destruction_mwh_ex=baseline,
        evpi_mwh_ex=evpi,
        evsi_mwh_ex=evsi,
        net_value_of_information_mwh_ex=evsi - current_channel.cost,
        evsi_mj_per_k_avoided=entropy_from_exergy(evsi, sink_c),
        ranked_channels=tuple(ranked),
        exergy_price_per_mwh_ex=exergy_price_per_mwh_ex,
    )
