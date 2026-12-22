"""Observation channel compilation, KL/DPI, Total Variation, and exact Bayes updates."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from .model import (
    EvidenceContradictionError,
    ValidationError,
    World,
    finite_float,
)
from .model_case import Channel, Observation

NAT_TO_BIT = 1.0 / math.log(2.0)
_STOCHASTIC_TOL = 1e-9


def normalize_distribution(dist: Mapping[str, float], what: str) -> Dict[str, float]:
    if not dist:
        raise ValidationError(f"{what} must have at least one entry")
    cleaned: Dict[str, float] = {}
    for key, raw in dist.items():
        mass = finite_float(raw, f"{what}[{key!r}]")
        if mass < 0.0:
            raise ValidationError(f"{what}[{key!r}] must be >= 0")
        cleaned[str(key)] = mass
    total = math.fsum(cleaned.values())
    if total <= 0.0:
        raise ValidationError(f"{what} must carry positive total mass")
    return {k: v / total for k, v in cleaned.items()}


def relative_entropy(p: Mapping[str, float], q: Mapping[str, float]) -> float:
    """Kullback-Leibler divergence D(p || q) in nats."""
    pn = normalize_distribution(p, "p")
    qn = normalize_distribution(q, "q")
    terms: List[float] = []
    for k, pm in pn.items():
        if pm == 0.0:
            continue
        qm = qn.get(k, 0.0)
        if qm <= 0.0:
            return math.inf
        terms.append(pm * math.log(pm / qm))
    return max(0.0, math.fsum(terms))


def total_variation(row_a: Mapping[str, float], row_b: Mapping[str, float]) -> float:
    """Exact Total Variation distance 0.5 * sum_s |P(s|a) - P(s|b)|."""
    signals = set(row_a) | set(row_b)
    return 0.5 * math.fsum(abs(row_a.get(s, 0.0) - row_b.get(s, 0.0)) for s in signals)


@dataclass(frozen=True)
class CompiledChannel:
    """Validated row-stochastic matrix compiled from a Channel primitive."""

    channel: Channel
    matrix: Mapping[str, Mapping[str, float]]
    signals: Tuple[str, ...]

    def push_forward(self, dist: Mapping[str, float]) -> Dict[str, float]:
        src = normalize_distribution(dist, "distribution")
        out: Dict[str, float] = {s: 0.0 for s in self.signals}
        for wid, mass in src.items():
            if mass == 0.0:
                continue
            if wid not in self.matrix:
                raise ValidationError(f"world {wid!r} missing from channel {self.channel.id!r}")
            for sig, prob in self.matrix[wid].items():
                out[sig] += mass * prob
        return normalize_distribution(out, "signal_law")

    def posterior(self, prior: Mapping[str, float], signal: str) -> Dict[str, float]:
        if signal not in self.signals:
            raise ValidationError(
                f"unknown signal {signal!r} for channel {self.channel.id!r}; "
                f"valid signals: {list(self.signals)}"
            )
        unnorm = {wid: prior[wid] * self.matrix[wid].get(signal, 0.0) for wid in prior}
        denom = math.fsum(unnorm.values())
        if denom <= 0.0:
            raise EvidenceContradictionError(
                f"contradictory observation: signal {signal!r} from channel "
                f"{self.channel.id!r} has zero likelihood under current prior"
            )
        return {wid: val / denom for wid, val in unnorm.items()}

    def signal_law_and_posteriors(
        self, prior: Mapping[str, float]
    ) -> List[Tuple[str, float, Dict[str, float]]]:
        rows: List[Tuple[str, float, Dict[str, float]]] = []
        for sig in self.signals:
            unnorm = {wid: prior[wid] * self.matrix[wid].get(sig, 0.0) for wid in prior}
            p_sig = math.fsum(unnorm.values())
            if p_sig <= 0.0:
                continue
            rows.append((sig, p_sig, {wid: v / p_sig for wid, v in unnorm.items()}))
        return rows


def compile_channel(channel: Channel, worlds: Sequence[World]) -> CompiledChannel:
    """Compile blind / named-partition / accuracy / matrix channel onto worlds."""
    wids = [w.id for w in worlds]
    wset = set(wids)
    obs = channel.observes
    mode = str(obs["mode"])
    raw_matrix: Dict[str, Dict[str, float]] = {}

    if mode == "blind":
        sig = str(obs.get("signal", "unresolved")).strip() or "unresolved"
        raw_matrix = {wid: {sig: 1.0} for wid in wids}
    elif mode == "partition":
        groups = obs.get("groups")
        if not isinstance(groups, Mapping) or not groups:
            raise ValidationError(
                f"channel {channel.id!r}: partition requires explicit named mapping "
                "'groups': {signal_label: [world_ids]}"
            )
        assigned: Dict[str, str] = {}
        for label, members in groups.items():
            sig_label = str(label).strip()
            if not sig_label:
                raise ValidationError(f"channel {channel.id!r}: partition label must be non-empty")
            if not isinstance(members, (list, tuple)) or not members:
                raise ValidationError(
                    f"channel {channel.id!r}: partition group {sig_label!r} must be non-empty"
                )
            for member in members:
                wid = str(member)
                if wid not in wset:
                    raise ValidationError(
                        f"channel {channel.id!r}: unknown world {wid!r} in group {sig_label!r}"
                    )
                if wid in assigned:
                    raise ValidationError(
                        f"channel {channel.id!r}: world {wid!r} is in multiple partition groups"
                    )
                assigned[wid] = sig_label
        missing = sorted(wset - set(assigned))
        if missing:
            raise ValidationError(f"channel {channel.id!r}: partition omits worlds {missing}")
        raw_matrix = {wid: {assigned[wid]: 1.0} for wid in wids}
    elif mode == "accuracy":
        acc = finite_float(obs.get("value"), f"channel {channel.id!r} accuracy.value")
        if not (0.0 <= acc <= 1.0):
            raise ValidationError(f"channel {channel.id!r}: accuracy must be in [0, 1]")
        if len(wids) == 1:
            raw_matrix = {wids[0]: {wids[0]: 1.0}}
        else:
            off = (1.0 - acc) / (len(wids) - 1)
            raw_matrix = {
                wid: {other: (acc if other == wid else off) for other in wids} for wid in wids
            }
    elif mode == "matrix":
        mat = obs.get("matrix")
        if not isinstance(mat, Mapping) or not mat:
            raise ValidationError(f"channel {channel.id!r}: matrix mode requires 'matrix' object")
        missing = [wid for wid in wids if wid not in mat]
        if missing:
            raise ValidationError(f"channel {channel.id!r}: matrix omits worlds {missing}")
        unknown = sorted(str(wid) for wid in mat if wid not in wset)
        if unknown:
            raise ValidationError(f"channel {channel.id!r}: matrix has unknown worlds {unknown}")
        for wid in wids:
            row = mat[wid]
            if not isinstance(row, Mapping) or not row:
                raise ValidationError(f"channel {channel.id!r}: world {wid!r} has empty signal row")
            clean: Dict[str, float] = {}
            for sig, p_raw in row.items():
                val = finite_float(p_raw, f"P({sig!r}|{wid!r})")
                if val < 0.0:
                    raise ValidationError(f"channel {channel.id!r}: negative probability")
                clean[str(sig)] = val
            total = math.fsum(clean.values())
            if abs(total - 1.0) > _STOCHASTIC_TOL:
                raise ValidationError(
                    f"channel {channel.id!r}: row {wid!r} sums to {total!r}, expected 1.0"
                )
            raw_matrix[wid] = {k: v / total for k, v in clean.items()}
    else:
        raise ValidationError(f"unsupported channel mode {mode!r}")

    signals = tuple(sorted({s for row in raw_matrix.values() for s in row}))
    return CompiledChannel(channel=channel, matrix=raw_matrix, signals=signals)


def dpi_projection(
    p: Mapping[str, float],
    q: Mapping[str, float],
    compiled: CompiledChannel,
    *,
    cap_nats: float = 1e6,
) -> Dict[str, Any]:
    """Audit the Data Processing Inequality D(Mp || Mq) <= D(p || q) in bits & nats."""
    full_n = min(relative_entropy(p, q), cap_nats)
    vis_n = min(
        relative_entropy(compiled.push_forward(p), compiled.push_forward(q)),
        cap_nats,
    )
    hid_n = max(0.0, full_n - vis_n)
    retention = 0.0 if full_n <= 1e-12 else min(1.0, vis_n / full_n)
    return {
        "channel_id": compiled.channel.id,
        "full_kl_nats": round(full_n, 12),
        "visible_kl_nats": round(vis_n, 12),
        "hidden_nats": round(hid_n, 12),
        "full_kl_bits": round(full_n * NAT_TO_BIT, 12),
        "visible_kl_bits": round(vis_n * NAT_TO_BIT, 12),
        "hidden_bits": round(hid_n * NAT_TO_BIT, 12),
        "retention_ratio": round(retention, 12),
        "dpi_holds": vis_n <= full_n + 1e-9,
    }


def apply_observations(
    prior: Mapping[str, float],
    observations: Sequence[Observation],
    compiled_by_id: Mapping[str, CompiledChannel],
) -> Tuple[Dict[str, float], List[Dict[str, Any]]]:
    """Sequentially update world probabilities by exact Bayes rule."""
    current = dict(prior)
    trace: List[Dict[str, Any]] = []
    for obs in observations:
        if obs.channel_id not in compiled_by_id:
            raise ValidationError(f"observation references unknown channel {obs.channel_id!r}")
        comp = compiled_by_id[obs.channel_id]
        p_sig = math.fsum(current[w] * comp.matrix[w].get(obs.signal, 0.0) for w in current)
        updated = comp.posterior(current, obs.signal)
        trace.append(
            {
                "channel_id": obs.channel_id,
                "signal": obs.signal,
                "signal_probability": round(p_sig, 12),
                "posterior": {k: round(v, 12) for k, v in sorted(updated.items())},
            }
        )
        current = updated
    return current, trace
