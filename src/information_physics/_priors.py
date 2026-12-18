"""Zero-dependency continuous-prior auto-discretization into finite WorldState lists."""

from __future__ import annotations

import math
from typing import Any, List, Mapping, Optional

from .identification import WorldState


def _inv_norm_cdf(p: float) -> float:
    """Acklam rational approximation to standard normal inverse CDF (error < 1.15e-9)."""
    if not (0.0 < p < 1.0):
        raise ValueError(f"quantile p must be in (0, 1), got {p!r}")
    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )
    p_low = 0.02425
    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if p <= 1.0 - p_low:
        q = p - 0.5
        r = q * q
        return ((((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q) / (
            ((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0
        )
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
        (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
    )


def _quantile_value(dist: str, params: Mapping[str, Any], p: float) -> float:
    kind = dist.strip().lower()
    if kind == "uniform":
        low = float(params["low"])
        high = float(params["high"])
        if high <= low:
            raise ValueError("uniform prior requires high > low")
        return low + p * (high - low)
    if kind == "triangular":
        low = float(params["low"])
        mode = float(params["mode"])
        high = float(params["high"])
        if not (low <= mode <= high) or high <= low:
            raise ValueError("triangular prior requires low <= mode <= high with high > low")
        fc = (mode - low) / (high - low)
        if p < fc:
            return low + math.sqrt(p * (high - low) * (mode - low))
        return high - math.sqrt((1.0 - p) * (high - low) * (high - mode))
    if kind == "normal":
        mean = float(params["mean"])
        std = float(params["std"])
        if std <= 0.0:
            raise ValueError("normal prior requires std > 0")
        return mean + std * _inv_norm_cdf(p)
    if kind == "lognormal":
        if "mu" in params and "sigma" in params:
            mu = float(params["mu"])
            sigma = float(params["sigma"])
        else:
            mean = float(params["mean"])
            std = float(params["std"])
            if mean <= 0.0 or std <= 0.0:
                raise ValueError("lognormal prior requires mean > 0 and std > 0")
            var_ratio = (std / mean) ** 2
            sigma = math.sqrt(math.log(1.0 + var_ratio))
            mu = math.log(mean) - 0.5 * sigma * sigma
        if sigma <= 0.0:
            raise ValueError("lognormal prior requires sigma > 0")
        return math.exp(mu + sigma * _inv_norm_cdf(p))
    raise ValueError(
        f"Unsupported continuous prior distribution {dist!r}; "
        "use 'normal', 'lognormal', 'triangular', or 'uniform'."
    )


def discretize_continuous_prior(
    distribution: str,
    *,
    n_quantiles: int = 5,
    id_prefix: str = "q",
    unit_label: str = "",
    protected_min: Optional[float] = None,
    protected_max: Optional[float] = None,
    exergy_destroyed_slope: Optional[float] = None,
    exergy_destroyed_intercept: float = 0.0,
    **params: Any,
) -> List[WorldState]:
    """Discretize a continuous prior into equal-probability midpoint quantile WorldStates."""
    if (
        not isinstance(n_quantiles, int)
        or isinstance(n_quantiles, bool)
        or not (2 <= n_quantiles <= 25)
    ):
        raise ValueError(f"n_quantiles must be an integer in [2, 25], got {n_quantiles!r}")

    prob = 1.0 / n_quantiles
    worlds: List[WorldState] = []
    suffix = f" {unit_label}".rstrip()
    for idx in range(n_quantiles):
        q = (idx + 0.5) / n_quantiles
        val = _quantile_value(distribution, params, q)
        if not math.isfinite(val):
            raise ValueError("continuous prior produced a non-finite quantile")
        safe = True
        if protected_min is not None and val < float(protected_min):
            safe = False
        if protected_max is not None and val > float(protected_max):
            safe = False
        ex_mwh: Optional[float] = None
        if exergy_destroyed_slope is not None:
            ex_mwh = max(
                0.0, float(exergy_destroyed_intercept) + float(exergy_destroyed_slope) * val
            )
        worlds.append(
            WorldState(
                id=f"{id_prefix}{idx + 1}",
                description=f"{distribution} p={q:.2f} quantile ({val:.4g}{suffix})",
                value=round(val, 6),
                probability=prob,
                protected_requirement_met=safe,
                exergy_destroyed_mwh=round(ex_mwh, 6) if ex_mwh is not None else None,
            )
        )
    return worlds


def worlds_from_continuous_prior_spec(spec: Mapping[str, Any]) -> List[WorldState]:
    """Parse a JSON ``continuous_prior`` object into discretized WorldStates."""
    dist = str(spec["distribution"])
    reserved = {
        "distribution",
        "n_quantiles",
        "id_prefix",
        "unit_label",
        "protected_min",
        "protected_max",
        "exergy_destroyed_slope",
        "exergy_destroyed_intercept",
    }
    params = {k: v for k, v in spec.items() if k not in reserved}
    return discretize_continuous_prior(
        dist,
        n_quantiles=int(spec.get("n_quantiles", 5)),
        id_prefix=str(spec.get("id_prefix", "q")),
        unit_label=str(spec.get("unit_label", "")),
        protected_min=spec.get("protected_min"),
        protected_max=spec.get("protected_max"),
        exergy_destroyed_slope=spec.get("exergy_destroyed_slope"),
        exergy_destroyed_intercept=float(spec.get("exergy_destroyed_intercept", 0.0)),
        **params,
    )


def resolve_worlds_payload(payload: Mapping[str, Any]) -> List[WorldState]:
    """Build WorldStates from explicit worlds or a continuous_prior spec."""
    if payload.get("worlds"):
        out: List[WorldState] = []
        for w in payload["worlds"]:
            prot = w.get("protected_requirement_met", True)
            if prot is not None and not isinstance(prot, bool):
                raise ValueError("protected_requirement_met must be boolean or null")
            out.append(
                WorldState(
                    id=str(w["id"]),
                    description=str(w.get("description", "")),
                    value=float(w.get("value", 0.0)),
                    probability=w.get("probability"),
                    protected_requirement_met=prot,
                    exergy_destroyed_mwh=w.get("exergy_destroyed_mwh"),
                )
            )
        return out
    if isinstance(payload.get("continuous_prior"), Mapping):
        return worlds_from_continuous_prior_spec(payload["continuous_prior"])
    raise ValueError("either 'worlds' or 'continuous_prior' is required")
